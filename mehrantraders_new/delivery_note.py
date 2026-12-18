import frappe
from frappe import _
from frappe.utils import escape_html, flt

from mehrantraders_new.api import get_sheet_item_groups


def set_weight_difference(doc, method=None):
	"""Set selling_qty, weight_difference and weight_difference_percent on each row.

	Keep in sync with public/js/delivery_note.js, which shows the same values while editing."""
	sheet_groups = set(get_sheet_item_groups())

	for row in doc.items:
		selling_qty = difference = percent = 0
		if not doc.is_return:
			selling_qty = flt(
				flt(row.get("qty_pcs")) * get_weight_per_piece(row, sheet_groups), row.precision("selling_qty")
			)
		# nothing to compare with when pieces or weight per piece is missing
		if selling_qty:
			difference = flt(flt(row.qty) - selling_qty, row.precision("weight_difference"))
			if flt(row.qty):
				percent = flt(difference * 100 / flt(row.qty), row.precision("weight_difference_percent"))

		row.selling_qty = selling_qty
		row.weight_difference = difference
		row.weight_difference_percent = percent


def get_weight_per_piece(row, sheet_groups):
	if row.item_group not in sheet_groups:
		if row.get("custom_selling_uom") == "Foot":
			return flt(row.get("foot"))
		if row.get("custom_selling_uom") == "Meter":
			return flt(row.get("meter"))
	return flt(row.weight_per_unit)


def validate_weight_tolerance(doc, method=None):
	"""Block submit if any row's weight differs from its selling qty, either way, by more than
	its tolerance. Rows without a tolerance are not checked."""
	failed = [
		row
		for row in doc.items
		if flt(row.get("tolerance")) > 0 and abs(flt(row.weight_difference_percent)) > flt(row.tolerance)
	]
	if not failed:
		return

	rows = "".join(
		"<li>{}</li>".format(
			_("Row #{0}: {1} - Qty {2}, Selling Qty {3}, Difference {4} ({5}), Tolerance {6}").format(
				row.idx,
				frappe.bold(escape_html(row.item_code or "")),
				row.get_formatted("qty"),
				row.get_formatted("selling_qty"),
				row.get_formatted("weight_difference"),
				frappe.bold(row.get_formatted("weight_difference_percent")),
				row.get_formatted("tolerance"),
			)
		)
		for row in failed
	)
	frappe.throw(
		_("Cannot submit. Weight difference is more than the allowed tolerance in:") + f"<ul>{rows}</ul>",
		title=_("Weight Tolerance Exceeded"),
	)
