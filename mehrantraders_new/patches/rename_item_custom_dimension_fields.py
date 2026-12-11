import json

import frappe

# Width/Length/Thickness/Density were re-added on Item through Customize Form, which
# prefixes fieldnames with "custom_". Rename them back to the plain fieldnames used by
# the weight calculation (item.py / item.js) and by custom/item.json.
FIELDS = ("width", "length", "thickness", "density")


def execute():
	for fieldname in FIELDS:
		old = f"custom_{fieldname}"
		old_name = frappe.db.get_value("Custom Field", {"dt": "Item", "fieldname": old})
		if not old_name:
			continue

		# a plain Custom Field of the same name must not exist alongside it
		plain_name = frappe.db.get_value("Custom Field", {"dt": "Item", "fieldname": fieldname})
		if plain_name:
			frappe.delete_doc("Custom Field", plain_name, ignore_permissions=True, force=True)

		frappe.db.sql(
			"update `tabCustom Field` set name=%s, fieldname=%s where name=%s",
			(f"Item-{fieldname}", fieldname, old_name),
		)
		frappe.db.sql(
			"update `tabCustom Field` set insert_after=%s where dt='Item' and insert_after=%s",
			(fieldname, old),
		)
		frappe.db.sql(
			"update `tabProperty Setter` set field_name=%s, name=replace(name, %s, %s) "
			"where doc_type='Item' and field_name=%s",
			(fieldname, old, fieldname, old),
		)

		# the plain column survives from the earlier field (with its data): keep it and
		# drop the new, empty custom_ column; otherwise rename the column
		if frappe.db.has_column("Item", fieldname):
			frappe.db.sql_ddl(f"alter table `tabItem` drop column `{old}`")
		else:
			frappe.db.sql_ddl(f"alter table `tabItem` change column `{old}` `{fieldname}` decimal(21,9) not null default 0")

	fix_field_order()
	frappe.db.updatedb("Item")
	frappe.clear_cache(doctype="Item")


def fix_field_order():
	"""Replace custom_* (and the nulls Customize Form saved for new fields) in Item's field_order."""
	ps = frappe.db.get_value(
		"Property Setter", {"doc_type": "Item", "property": "field_order"}, ["name", "value"], as_dict=True
	)
	if not ps:
		return

	order = json.loads(ps.value)
	order = [f[len("custom_") :] if f and f.startswith("custom_") and f[len("custom_") :] in FIELDS else f for f in order]
	missing = iter([f for f in FIELDS if f not in order])
	order = [f if f is not None else next(missing, None) for f in order]
	order = [f for f in order if f]

	for f in FIELDS:  # still missing: put them right after the section break
		if f not in order and "weight_calc_section" in order:
			order.insert(order.index("weight_calc_section") + 1 + FIELDS.index(f), f)

	frappe.db.set_value("Property Setter", ps.name, "value", json.dumps(order))
