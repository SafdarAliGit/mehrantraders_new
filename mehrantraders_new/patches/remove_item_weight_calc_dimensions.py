import frappe

# Removed from custom/item.json; migrate's customization sync only adds/updates,
# so delete the Custom Fields explicitly.
FIELDS = ("width", "length", "thickness", "density", "weight_calc_col_break")


def execute():
	for fieldname in FIELDS:
		name = frappe.db.get_value("Custom Field", {"dt": "Item", "fieldname": fieldname})
		if name:
			frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)

	frappe.clear_cache(doctype="Item")
