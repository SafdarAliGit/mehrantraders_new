import frappe
from frappe import _
from frappe.utils import escape_html, flt

from mehrantraders_new.api import get_sheet_item_groups
from mehrantraders_new.purchase_order import get_weight_per_piece


def set_weight_difference(doc, method=None):
	"""Set purchase_qty, weight_difference and weight_difference_percent on each row.

	Keep in sync with public/js/purchase_receipt.js, which shows the same values while editing."""
	sheet_groups = set(get_sheet_item_groups())

	for row in doc.items:
		purchase_qty = difference = percent = 0
		if not doc.is_return:
			purchase_qty = flt(
				flt(row.get("qty_pcs")) * get_weight_per_piece(row, sheet_groups), row.precision("purchase_qty")
			)
		# nothing to compare with when pieces or weight per piece is missing
		if purchase_qty:
			difference = flt(flt(row.qty) - purchase_qty, row.precision("weight_difference"))
			if flt(row.qty):
				percent = flt(difference * 100 / flt(row.qty), row.precision("weight_difference_percent"))

		row.purchase_qty = purchase_qty
		row.weight_difference = difference
		row.weight_difference_percent = percent


def validate_weight_tolerance(doc, method=None):
	"""Block submit if any row's weight differs from its purchase qty, either way, by more than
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
			_("Row #{0}: {1} - Qty {2}, Purchase Qty {3}, Difference {4} ({5}), Tolerance {6}").format(
				row.idx,
				frappe.bold(escape_html(row.item_code or "")),
				row.get_formatted("qty"),
				row.get_formatted("purchase_qty"),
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
