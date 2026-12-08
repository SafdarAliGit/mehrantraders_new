// Calculates row qty (kg) from pieces for sales transaction child tables.
//  Coil item groups:   qty = W * L * T * Density * Qty(pcs) * (1 + Tolerance%/100)
//  Other item groups:  qty = (Foot or Meter, by row UOM) * Qty(pcs) * (1 + Tolerance%/100)
//
// Quotation Item ("Sheets" item groups only): qty = row.weight_per_unit * Qty(pcs) * (1 + Tolerance%/100),
// where weight_per_unit (W * L * T * Density) is computed on the Item and fetched into the row.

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

	async function set_qty(cdt, cdn, weight_per_unit) {
		const row = locals[cdt][cdn];
		if (!weight_per_unit || !flt(row.qty_pcs)) return;
		const qty = flt(weight_per_unit * flt(row.qty_pcs) * (1 + flt(row.tolerance) / 100), precision("qty", row));
		if (qty !== flt(row.qty)) {
			await frappe.model.set_value(cdt, cdn, "qty", qty);
		}
	}

	async function calculate_qty_from_pcs(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row || !row.item_code || !flt(row.qty_pcs)) return;

		const [coil_groups, item_group] = await Promise.all([get_coil_groups(), get_item_group(row)]);
		let weight_per_unit = 0;

		if (item_group && coil_groups.has(item_group)) {
			weight_per_unit = flt(row.width) * flt(row.length) * flt(row.thickness) * flt(row.density);
		} else if (row.custom_selling_uom === "Foot") {
			weight_per_unit = flt(row.foot);
		} else if (row.custom_selling_uom === "Meter") {
			weight_per_unit = flt(row.meter);
		}

		await set_qty(cdt, cdn, weight_per_unit);
	}

	const handlers = {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details / fetch_from to populate the row
			frappe.after_ajax(() => calculate_qty_from_pcs(frm, cdt, cdn));
		},
	};
	TRIGGER_FIELDS.forEach((f) => (handlers[f] = calculate_qty_from_pcs));

	CHILD_DOCTYPES.forEach((dt) => frappe.ui.form.on(dt, handlers));

	// ---- Quotation Item ----
	//  Only for items in "Sheets" or its child groups:
	//  qty = row.weight_per_unit * Qty(pcs) * (1 + Tolerance%/100)
	//  Runs on qty_pcs, tolerance and item_code. If qty_pcs or weight_per_unit is 0,
	//  qty is left as entered.

	let sheet_groups_promise = null;
	function get_sheet_groups() {
		if (!sheet_groups_promise) {
			sheet_groups_promise = frappe
				.xcall("mehrantraders_new.api.get_sheet_item_groups")
				.then((groups) => new Set(groups || []))
				.catch(() => {
					sheet_groups_promise = null;
					return new Set();
				});
		}
		return sheet_groups_promise;
	}

	async function calculate_quotation_qty(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (!row || !row.item_code) return;

		const [sheet_groups, item_group] = await Promise.all([get_sheet_groups(), get_item_group(row)]);
		row = locals[cdt][cdn];
		if (!row || !item_group || !sheet_groups.has(item_group)) return;

		await set_qty(cdt, cdn, flt(row.weight_per_unit));
	}

	frappe.ui.form.on("Quotation Item", {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details (item_group, weight_per_unit) so our qty isn't overwritten
			frappe.after_ajax(() => calculate_quotation_qty(frm, cdt, cdn));
		},
		qty_pcs: calculate_quotation_qty,
		tolerance: calculate_quotation_qty,
	});

	window.mehrantraders_new = Object.assign(window.mehrantraders_new || {}, {
		calculate_qty_from_pcs,
		calculate_quotation_qty,
	});
})();
