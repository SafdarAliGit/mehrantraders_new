// Calculates row qty (kg) from pieces for sales transaction child tables.
//  Coil item groups:   qty = W * L * T * Density * Qty(pcs) * (1 + Tolerance%/100)
//  Other item groups:  qty = (Foot or Meter, by row UOM) * Qty(pcs) * (1 + Tolerance%/100)
//
// Quotation Item: W * L * T * Density is computed on the Item as `base`; the row gets a
// read-only `base` (Item base for coil items, Item foot/meter for others) and
// qty = base * Qty(pcs) * (1 + Tolerance%/100).

(function () {
	const CHILD_DOCTYPES = [
		"Sales Order Item",
		"Delivery Note Item",
		"Sales Invoice Item",
	];
	const TRIGGER_FIELDS = [
		"qty_pcs", "width", "length", "thickness", "density",
		"tolerance", "foot", "meter", "custom_selling_uom", "item_group",
	];

	let coil_groups_promise = null;
	function get_coil_groups() {
		if (!coil_groups_promise) {
			coil_groups_promise = frappe
				.xcall("mehrantraders_new.api.get_coil_item_groups")
				.then((groups) => new Set(groups || []))
				.catch(() => {
					coil_groups_promise = null;
					return new Set();
				});
		}
		return coil_groups_promise;
	}

	async function get_item_group(row) {
		if (row.item_group) return row.item_group;
		if (!row.item_code) return null;
		const r = await frappe.db.get_value("Item", row.item_code, "item_group");
		return r && r.message ? r.message.item_group : null;
	}

	async function set_qty(cdt, cdn, base) {
		const row = locals[cdt][cdn];
		if (!base || !flt(row.qty_pcs)) return;
		const qty = flt(base * flt(row.qty_pcs) * (1 + flt(row.tolerance) / 100), precision("qty", row));
		if (qty !== flt(row.qty)) {
			await frappe.model.set_value(cdt, cdn, "qty", qty);
		}
	}

	async function calculate_qty_from_pcs(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row || !row.item_code || !flt(row.qty_pcs)) return;

		const [coil_groups, item_group] = await Promise.all([get_coil_groups(), get_item_group(row)]);
		let base = 0;

		if (item_group && coil_groups.has(item_group)) {
			base = flt(row.width) * flt(row.length) * flt(row.thickness) * flt(row.density);
		} else if (row.custom_selling_uom === "Foot") {
			base = flt(row.foot);
		} else if (row.custom_selling_uom === "Meter") {
			base = flt(row.meter);
		}

		await set_qty(cdt, cdn, base);
	}

	const handlers = {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details / fetch_from to populate the row
			frappe.after_ajax(() => calculate_qty_from_pcs(frm, cdt, cdn));
		},
	};
	TRIGGER_FIELDS.forEach((f) => (handlers[f] = calculate_qty_from_pcs));

	CHILD_DOCTYPES.forEach((dt) => frappe.ui.form.on(dt, handlers));

	// ---- Quotation Item: base comes from Item ----
	//  Coil item groups:  base = Item.base (W * L * T * Density, computed on Item)
	//  Other item groups: base = Item.foot / Item.meter, by row custom_selling_uom
	//  qty = base * Qty(pcs) * (1 + Tolerance%/100)

	async function calculate_quotation_qty(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (!row) return;

		let base = 0;
		if (row.item_code) {
			const [coil_groups, r] = await Promise.all([
				get_coil_groups(),
				frappe.db.get_value("Item", row.item_code, ["item_group", "base", "foot", "meter"]),
			]);
			const item = (r && r.message) || {};
			row = locals[cdt][cdn];
			if (!row) return;
			const item_group = row.item_group || item.item_group;

			if (item_group && coil_groups.has(item_group)) {
				base = flt(item.base);
			} else if (row.custom_selling_uom === "Foot") {
				base = flt(item.foot);
			} else if (row.custom_selling_uom === "Meter") {
				base = flt(item.meter);
			}
		}

		base = flt(base, precision("base", row));
		if (base !== flt(row.base)) {
			await frappe.model.set_value(cdt, cdn, "base", base);
		}
		await set_qty(cdt, cdn, base);
	}

	frappe.ui.form.on("Quotation Item", {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details to finish so our qty isn't overwritten
			frappe.after_ajax(() => calculate_quotation_qty(frm, cdt, cdn));
		},
		item_group: calculate_quotation_qty,
		custom_selling_uom: calculate_quotation_qty,
		qty_pcs: calculate_quotation_qty,
		tolerance: calculate_quotation_qty,
	});

	window.mehrantraders_new = Object.assign(window.mehrantraders_new || {}, {
		calculate_qty_from_pcs,
		calculate_quotation_qty,
	});
})();
