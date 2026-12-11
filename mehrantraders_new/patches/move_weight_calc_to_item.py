import json

import frappe
from frappe.modules.utils import sync_customizations

def execute():
	# Item fields (width, length, thickness, density, foot, meter), their read-only
	# Quotation Item copies and the Quotation Item field order are defined in custom/*.json; sync them now so
	# the backfill below can use them (migrate syncs customizations after patches).
	sync_customizations("mehrantraders_new")

	for fieldname, after in (("tolerance", "weight_per_unit"), ("custom_selling_uom", "tolerance")):
		name = f"Quotation Item-{fieldname}"
		if frappe.db.exists("Custom Field", name):
			frappe.db.set_value("Custom Field", name, "insert_after", after)

	fix_quotation_item_field_order()

	# fill weight_per_unit for existing items (Item.width etc. were removed later)
	if not frappe.db.has_column("Item", "width"):
		frappe.clear_cache(doctype="Quotation Item")
		return

	for item in frappe.get_all(
		"Item",
		filters={"width": ["!=", 0]},
		fields=["name", "width", "length", "thickness", "density"],
	):
		weight_per_unit = (item.width or 0) * (item.length or 0) * (item.thickness or 0) * (item.density or 0)
		frappe.db.set_value("Item", item.name, "weight_per_unit", weight_per_unit, update_modified=False)

	frappe.clear_cache(doctype="Item")
	frappe.clear_cache(doctype="Quotation Item")


def fix_quotation_item_field_order():
	ps = frappe.db.get_value(
		"Property Setter",
		{"doc_type": "Quotation Item", "property": "field_order"},
		["name", "value"],
		as_dict=True,
	)
	if not ps:
		return
	order = [f for f in json.loads(ps.value) if f]
	for fieldname, after in (("weight_per_unit", "qty_pcs"), ("custom_selling_uom", "tolerance")):
		if fieldname in order:
			order.remove(fieldname)
		order.insert(order.index(after) + 1, fieldname)
	frappe.db.set_value("Property Setter", ps.name, "value", json.dumps(order))
