# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class RollToSheet(Document):
	def validate(self):
		self.validate_source_rolls()
		self.calculate_sheet_weights()
		self.calculate_totals()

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

	def calculate_sheet_weights(self):
		for row in self.sheets:
			row.weight = flt(
				flt(row.width) * flt(row.length) * flt(row.density) * cint(row.qty_pcs), 2
			)

	def calculate_totals(self):
		self.total_roll_qty = flt(sum(flt(r.qty) for r in self.source_rolls), 2)
		self.total_sheet_weight = flt(sum(flt(r.weight) for r in self.sheets), 2)
		self.balance_weight = flt(flt(self.total_roll_qty) - flt(self.total_sheet_weight), 2)
