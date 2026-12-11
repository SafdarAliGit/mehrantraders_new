import frappe
from frappe.utils import flt

SHEETS_ITEM_GROUP = "Sheets"


def calculate_weight_per_unit(doc, method=None):
	"""Item weight_per_unit = Width × Length × Thickness × Density (used for coil qty calculation).

	Only set when all four dimensions are filled, so a manually entered weight_per_unit
	on other items is kept. Uses doc.get() since the fields are added through Customize Form."""
	weight_per_unit = (
		flt(doc.get("width")) * flt(doc.get("length")) * flt(doc.get("thickness")) * flt(doc.get("density"))
	)
	if weight_per_unit:
		doc.weight_per_unit = weight_per_unit


@frappe.whitelist()
def is_sheet_item_group(item_group=None):
	"""True if item_group is "Sheets" or any of its descendants."""
	if not item_group or not frappe.db.exists("Item Group", SHEETS_ITEM_GROUP):
		return False
	if item_group == SHEETS_ITEM_GROUP:
		return True
	sheets = frappe.db.get_value("Item Group", SHEETS_ITEM_GROUP, ["lft", "rgt"], as_dict=True)
	group = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"], as_dict=True)
	return bool(group and sheets.lft < group.lft and group.rgt < sheets.rgt)
