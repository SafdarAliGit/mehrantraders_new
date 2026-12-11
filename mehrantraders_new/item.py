import frappe
from frappe.utils import flt

SHEETS_ITEM_GROUP = "Sheets"
# Same as the Item-density custom field default (steel, kg per mm³)
DEFAULT_DENSITY = 0.00000785


def calculate_weight_per_unit(doc, method=None):
	"""Item weight_per_unit = Width × Length × Thickness × Density (used for coil qty calculation).

	Only set when all four dimensions are filled, so a manually entered weight_per_unit
	on other items is kept."""
	# density is read-only; the browser may send 0 if it holds a cached Item meta
	# from before the default was added, so fall back to the default here
	if not flt(doc.density):
		doc.density = DEFAULT_DENSITY

	weight_per_unit = flt(doc.width) * flt(doc.length) * flt(doc.thickness) * flt(doc.density)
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


def set_density_default():
	"""after_migrate: make the Item-density default from custom/item.json show up.

	bench migrate clears the cache *before* it syncs custom/*.json and not after, so a
	meta cached in between stays stale (no default on the form). Clearing the Item
	cache here also resets metadata_version, so browsers drop their cached Item meta."""
	cf = frappe.db.get_value(
		"Custom Field", {"dt": "Item", "fieldname": "density"}, ["name", "default", "precision"], as_dict=True
	)
	if cf and (flt(cf.default) != DEFAULT_DENSITY or cf.precision != "8"):
		frappe.db.set_value("Custom Field", cf.name, {"default": "0.00000785", "precision": "8"})
		frappe.db.updatedb("Item")  # sync the tabItem.density column default

	frappe.clear_cache(doctype="Item")
