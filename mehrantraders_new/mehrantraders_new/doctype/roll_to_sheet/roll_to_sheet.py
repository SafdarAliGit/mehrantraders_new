# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class RollToSheet(Document):
	def validate(self):
		self.validate_source_rolls()
		self.validate_sheet_items()
		self.calculate_sheet_weights()
		self.calculate_totals()
		self.validate_charges()

	def before_submit(self):
		self.validate_stock_entry_data()

	def on_submit(self):
		self.make_stock_entry()
		mehran_settings = frappe.get_cached_doc("Mehran Settings")
		if mehran_settings.enable_je_of_expenses_on_roll_to_sheet:
			self.make_charge_journal_entries()

	def on_cancel(self):
		self.cancel_charge_journal_entries()
		self.cancel_stock_entry()

	def get_charges(self):
		"""(amount field, expense account field, party field, JE link field, label)"""
		charges = [
			("cutter_charges", "cutter_charges_expense_account", "cutter", "cutter_charges_je", _("Cutter Charges")),
			(
				"transportation_charges",
				"transportation_charges_expense_account",
				"transporter",
				"transportation_charges_je",
				_("Transportation Charges"),
			),
		]
		# Weightbridge JE only when the weighing charges are borne by us
		if cint(self.weight_charges_ourself):
			charges.insert(
				0,
				(
					"weightbridge_charges",
					"weightbridge_charges_expense_account",
					"cutter",
					"weightbridge_charges_je",
					_("Weightbridge Charges"),
				),
			)
		return charges

	def validate_charges(self):
		# Expense account and supplier are needed only when charges are booked via Journal Entry
		mehran_settings = frappe.get_cached_doc("Mehran Settings")
		if not mehran_settings.enable_je_of_expenses_on_roll_to_sheet:
			return

		for amount_field, account_field, party_field, _je_field, label in self.get_charges():
			if flt(self.get(amount_field)) <= 0:
				continue
			if not self.get(account_field):
				frappe.throw(
					_("{0} is mandatory when {1} is greater than zero").format(
						frappe.bold(self.meta.get_label(account_field)), frappe.bold(label)
					)
				)
			if not self.get(party_field):
				frappe.throw(
					_("{0} is mandatory when {1} is greater than zero").format(
						frappe.bold(self.meta.get_label(party_field)), frappe.bold(label)
					)
				)

	def get_company(self):
		return frappe.db.get_value("Warehouse", self.warehouse, "company")

	def make_charge_journal_entries(self):
		company = self.get_company()
		payable_account = frappe.get_cached_value("Company", company, "default_payable_account")

		for amount_field, account_field, party_field, je_field, label in self.get_charges():
			amount = flt(self.get(amount_field))
			if amount <= 0 or not self.get(account_field):
				continue
			if not payable_account:
				frappe.throw(
					_("Please set Default Payable Account in Company {0}").format(frappe.bold(company))
				)

			je = frappe.new_doc("Journal Entry")
			je.voucher_type = "Journal Entry"
			je.company = company
			je.posting_date = self.date
			je.user_remark = _("{0} against Roll To Sheet {1}").format(label, self.name)
			je.append(
				"accounts",
				{
					"account": self.get(account_field),
					"debit_in_account_currency": amount,
				},
			)
			je.append(
				"accounts",
				{
					"account": payable_account,
					"party_type": "Supplier",
					"party": self.get(party_field),
					"credit_in_account_currency": amount,
				},
			)
			je.insert()
			je.submit()
			self.db_set(je_field, je.name)

	def cancel_charge_journal_entries(self):
		for je_field in ("cutter_charges_je", "weightbridge_charges_je", "transportation_charges_je"):
			je_name = self.get(je_field)
			if not je_name:
				continue
			je = frappe.get_doc("Journal Entry", je_name)
			if je.docstatus == 1:
				je.cancel()

	def validate_stock_entry_data(self):
		if not self.warehouse:
			frappe.throw(_("Warehouse is required to consume Source Rolls"))

		for row in self.source_rolls:
			if flt(row.qty) <= 0:
				frappe.throw(
					_("Source Roll Row {0}: Qty must be greater than zero for Batch {1}").format(
						row.idx, frappe.bold(row.batch_no)
					)
				)

		if not self.sheets:
			frappe.throw(_("Please add at least one Sheet row"))

		for row in self.sheets:
			if not row.target_warehouse:
				frappe.throw(_("Sheet Row {0}: Target Warehouse is required").format(row.idx))
			if flt(row.manual_weight) <= 0:
				frappe.throw(_("Sheet Row {0}: Manual Weight must be greater than zero").format(row.idx))

			if frappe.get_cached_value("Item", row.item_code, "has_batch_no"):
				if not row.batch:
					frappe.throw(
						_("Sheet Row {0}: Batch is required for Item {1}").format(
							row.idx, frappe.bold(row.item_code)
						)
					)
				if frappe.db.get_value("Batch", row.batch, "item") != row.item_code:
					frappe.throw(
						_("Sheet Row {0}: Batch {1} does not belong to Item {2}").format(
							row.idx, frappe.bold(row.batch), frappe.bold(row.item_code)
						)
					)

	def make_stock_entry(self):
		se = frappe.new_doc("Stock Entry")
		se.stock_entry_type = "Repack"
		se.purpose = "Repack"
		se.company = frappe.db.get_value("Warehouse", self.warehouse, "company")
		se.posting_date = self.date
		se.set_posting_time = 1
		se.remarks = _("Against Roll To Sheet {0}").format(self.name)

		for row in self.source_rolls:
			se.append(
				"items",
				{
					"s_warehouse": self.warehouse,
					"item_code": row.item_code,
					"batch_no": row.batch_no,
					"use_serial_batch_fields": 1,
					"qty": flt(row.qty),
				},
			)

		for row in self.sheets:
			se.append(
				"items",
				{
					"t_warehouse": row.target_warehouse,
					"item_code": row.item_code,
					"batch_no": row.batch if row.batch else None,
					"use_serial_batch_fields": 1 if row.batch else 0,
					"qty": flt(row.manual_weight),
					"is_finished_item": 1,
					"set_basic_rate_manually": 1,
				},
			)

		mehran_settings = frappe.get_cached_doc("Mehran Settings")
		if not mehran_settings.enable_je_of_expenses_on_roll_to_sheet:
			self.add_charges_as_additional_costs(se)

		se.insert()
		se.submit()
		self.db_set("stock_entry", se.name)

	def add_charges_as_additional_costs(self, se):
		"""Add charges to Stock Entry Additional Costs so they are included in the sheets' valuation"""
		charges = [(label, flt(self.get(amount_field))) for amount_field, _a, _p, _j, label in self.get_charges()]
		charges = [(label, amount) for label, amount in charges if amount > 0]
		if not charges:
			return

		expense_account = frappe.get_cached_value(
			"Company", se.company, "expenses_included_in_valuation"
		)
		if not expense_account:
			frappe.throw(
				_("Please set Expenses Included In Valuation account in Company {0}").format(
					frappe.bold(se.company)
				)
			)

		for label, amount in charges:
			se.append(
				"additional_costs",
				{
					"expense_account": expense_account,
					"description": label,
					"amount": amount,
					"base_amount": amount,
					"exchange_rate": 1,
				},
			)

	def cancel_stock_entry(self):
		if not self.stock_entry:
			return
		se = frappe.get_doc("Stock Entry", self.stock_entry)
		if se.docstatus == 1:
			se.cancel()

	def validate_source_rolls(self):
		for row in self.source_rolls:
			if not row.batch_no:
				continue
			batch_item, batch_qty = frappe.db.get_value("Batch", row.batch_no, ["item", "batch_qty"])
			if row.item_code and batch_item != row.item_code:
				frappe.throw(
					_("Row {0}: Batch {1} does not belong to Item {2}").format(
						row.idx, frappe.bold(row.batch_no), frappe.bold(row.item_code)
					)
				)
			row.qty = flt(batch_qty, 2)

	def validate_sheet_items(self):
		for row in self.sheets:
			if not (row.sales_order and row.item_code):
				continue
			if not frappe.db.exists(
				"Sales Order Item", {"parent": row.sales_order, "item_code": row.item_code}
			):
				frappe.throw(
					_("Row {0}: Item {1} does not exist in Sales Order {2}").format(
						row.idx, frappe.bold(row.item_code), frappe.bold(row.sales_order)
					)
				)

	def calculate_sheet_weights(self):
		for row in self.sheets:
			row.weight = flt(
				flt(row.width) * flt(row.length) * flt(row.density) * cint(row.qty_pcs), 2
			)

	def calculate_totals(self):
		self.total_roll_qty = flt(sum(flt(r.qty) for r in self.source_rolls), 2)
		self.total_sheet_weight = flt(sum(flt(r.weight) for r in self.sheets), 2)
		self.balance_weight = flt(flt(self.total_roll_qty) - flt(self.total_sheet_weight), 2)
		self.weightbridge_weight = flt(sum(flt(r.manual_weight) for r in self.sheets), 2)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_sales_order_items(doctype, txt, searchfield, start, page_len, filters):
	sales_order = filters.get("sales_order")
	if not sales_order:
		return []

	soi = frappe.qb.DocType("Sales Order Item")
	item = frappe.qb.DocType("Item")
	query = (
		frappe.qb.from_(soi)
		.inner_join(item)
		.on(item.name == soi.item_code)
		.select(soi.item_code, soi.item_name)
		.distinct()
		.where(
			(soi.parent == sales_order)
			& (soi.parenttype == "Sales Order")
			& ((soi.item_code.like(f"%{txt}%")) | (soi.item_name.like(f"%{txt}%")))
		)
	)

	item_group = filters.get("item_group")
	if item_group:
		item_groups = [item_group, *frappe.db.get_descendants("Item Group", item_group)]
		query = query.where(item.item_group.isin(item_groups))

	return (
		query.orderby(soi.item_code)
		.limit(page_len)
		.offset(start)
		.run()
	)
