from frappe.utils import flt

from mehrantraders_new.api import get_sheet_item_groups


def set_weight_difference(doc, method=None):
	"""Set purchase_qty, weight_difference and weight_difference_percent on each row.

	Keep in sync with public/js/purchase_order.js, which shows the same values while editing."""
	sheet_groups = set(get_sheet_item_groups())

	for row in doc.items:
		difference = percent = 0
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


def get_weight_per_piece(row, sheet_groups):
	if row.item_group not in sheet_groups:
		if row.get("purchase_uom") == "Foot":
			return flt(row.get("foot"))
		if row.get("purchase_uom") == "Meter":
			return flt(row.get("meter"))
	return flt(row.weight_per_unit)
