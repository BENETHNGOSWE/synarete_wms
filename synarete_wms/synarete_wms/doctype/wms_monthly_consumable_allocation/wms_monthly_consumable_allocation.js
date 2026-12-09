frappe.ui.form.on("WMS Monthly Consumable Allocation", {
    refresh(frm) {
        if (frm.is_new() || frm.doc.docstatus !== 0) return;
        if (frm.doc.allocation_type === "Initial Monthly Allocation" && frm.doc.status !== "Approved") {
            frm.add_custom_button(__("Approve Initial Allocation"), () => {
                frm.call("approve_initial_allocation").then(() => frm.reload_doc());
            }, __("Actions"));
            frm.set_intro(__("Initial monthly allocation must be approved by a Stock Manager or Warehouse Manager before Submit."), "orange");
        } else if (frm.doc.allocation_type === "Additional Allocation") {
            frm.set_intro(__("Additional allocations are separate records. Enter a reason before submitting."), "blue");
        }
    },
    allocation_type(frm) {
        frm.refresh();
    },
    month_start(frm) {
        if (!frm.doc.month_start) return;
        const d = frappe.datetime.str_to_obj(frm.doc.month_start);
        if (d.getDate() !== 1) {
            frappe.msgprint(__("Choose the first day of the reporting month."));
        }
    },
});

frappe.ui.form.on("WMS Monthly Consumable Allocation Item", {
    item_code(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.item_code) return;
        frappe.db.get_value("Item", row.item_code, ["item_name", "stock_uom", "is_stock_item"]).then((r) => {
            const v = r.message || {};
            frappe.model.set_value(cdt, cdn, "item_name", v.item_name);
            frappe.model.set_value(cdt, cdn, "uom", v.stock_uom);
            if (!v.is_stock_item) {
                frappe.msgprint(__("Choose a stock Item so warehouse quantities can be transferred."));
            }
        });
    },
});
