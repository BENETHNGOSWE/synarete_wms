frappe.ui.form.on("Site Work Order", {
    onload(frm) {
        if (!frm.is_new()) {
            return;
        }
        const roles = warehouse_role_flags();
        if (roles.can_engineer && !roles.can_warehouse && !frm.doc.engineer) {
            frappe.db.get_value("Employee", { user_id: frappe.session.user }, "name").then((r) => {
                if (r && r.message && r.message.name) {
                    frm.set_value("engineer", r.message.name);
                }
            });
        }
    },

    refresh(frm) {
        if (frm.is_new()) {
            if (!frm.doc.engineer) {
                frm.dashboard.set_headline_alert(
                    __("Assign the Engineer who will do this job. They will see it when they log in."),
                    "orange"
                );
            }
            return;
        }

        const roles = warehouse_role_flags();
        const material = __("Material");

        if (frm.doc.docstatus === 0 && frm.doc.status === "Draft") {
            const submit_work_order = () => {
                frappe.confirm(
                    __("Submit this Site Work Order for Stock Manager review?"),
                    () => apply_swo_action(frm, "Submit")
                );
            };

            frm.page.set_primary_action(
                __("Submit"),
                submit_work_order,
                "octicon octicon-check"
            );
            frm.add_custom_button(__("Submit for Review"), submit_work_order, material);
        }

        if (frm.doc.status === "Pending Stock Review" && roles.can_warehouse) {
            const add_approve = (allow_self) => {
                const is_owner = frm.doc.owner === frappe.session.user;
                if (!allow_self && is_owner && !roles.is_system) {
                    frm.dashboard.set_headline_alert(
                        __("You created this work order. Another Warehouse or Stock Manager must Approve. Or tick Allow Self-Approve in WMS Settings."),
                        "orange"
                    );
                } else {
                    frm.add_custom_button(__("Approve"), () => {
                        frappe.confirm(
                            __("Approve this work order for warehouse issue?"),
                            () => apply_swo_action(frm, "Approve")
                        );
                    }, material);
                }
                frm.add_custom_button(__("Reject"), () => {
                    frappe.confirm(
                        __("Reject this work order?"),
                        () => apply_swo_action(frm, "Reject")
                    );
                }, material);
            };
            frappe.db.get_single_value("WMS Settings", "allow_self_approve").then((v) => {
                add_approve(cint(v));
            });
        }

        if (roles.can_warehouse && ["Approved", "Issued", "In Progress"].includes(frm.doc.status)) {
            frm.add_custom_button(__("Issue Material"), () => {
                open_or_create_material_issue(frm);
            }, material);
        }

        if (frm.doc.material_issue) {
            frm.add_custom_button(__("Open Material Issue"), () => {
                frappe.set_route("Form", "WMS Material Issue", frm.doc.material_issue);
            }, material);

            if (roles.can_engineer || roles.can_warehouse) {
                frm.add_custom_button(__("Consume Material"), () => {
                    frappe.new_doc("WMS Material Consumption", {
                        site: frm.doc.site,
                        engineer: frm.doc.engineer,
                        material_issue: frm.doc.material_issue,
                    });
                }, material);

                frm.add_custom_button(__("Return Material"), () => {
                    frappe.new_doc("WMS Material Closeout", {
                        work_order_type: "Site Work Order",
                        work_order: frm.doc.name,
                        site: frm.doc.site,
                        engineer: frm.doc.engineer,
                    });
                }, material);
            }
        } else if (frm.doc.status === "Approved" && roles.can_engineer && !roles.can_warehouse) {
            frm.dashboard.set_headline_alert(
                __("Work order approved. Waiting for warehouse to issue material."),
                "orange"
            );
        }

        if (frm.doc.status === "Approved" && roles.can_warehouse) {
            frm.add_custom_button(__("Mark Issued"), () => {
                apply_swo_action(frm, "Mark Issued");
            }, material);
        }

        if (frm.doc.status === "Issued" && (roles.can_engineer || roles.can_warehouse)) {
            frm.add_custom_button(__("Start Work"), () => {
                apply_swo_action(frm, "Start Work");
            }, material);
        }

        if (frm.doc.status === "Pending Final Approval" && (frappe.user_roles || []).some((role) => ["General Manager", "Assistant General Manager"].includes(role))) {
            frm.add_custom_button(__("Approve Final Closure"), () => {
                frappe.confirm(
                    __("Approve final closure of this work order?"),
                    () => apply_swo_action(frm, "Approve Final Closure")
                );
            }, material);
        }

        if (
            ["Approved", "Issued", "In Progress"].includes(frm.doc.status)
            && (roles.can_engineer || roles.can_warehouse)
        ) {
            const close_work_order = () => {
                frappe.xcall(
                    "synarete_wms.synarete_wms.utils.closeout.can_complete_work_order",
                    {
                        work_order_type: "Site Work Order",
                        work_order: frm.doc.name,
                    }
                ).then((result) => {
                    if (result && !cint(result.ok)) {
                        frappe.confirm(
                            __(result.message || "Return Material first."),
                            () => {
                                frappe.new_doc("WMS Material Closeout", {
                                    work_order_type: "Site Work Order",
                                    work_order: frm.doc.name,
                                    site: frm.doc.site,
                                    engineer: frm.doc.engineer,
                                });
                            }
                        );
                        return;
                    }
                    frappe.confirm(
                        __("Close this Site Work Order?"),
                        () => apply_swo_action(frm, "Close Work Order")
                    );
                });
            };
            frm.add_custom_button(__("Close Work Order"), close_work_order);
            frm.add_custom_button(__("Close Work Order"), close_work_order, material);
        }
    },

    planned_date(frm) {
        if (frm.doc.planned_date && frm.doc.planned_date < frappe.datetime.get_today()) {
            frappe.msgprint({
                message: __("Planned Date is in the past."),
                indicator: "orange",
            });
        }
    },
});

frappe.ui.form.on("Site Work Order Item", {
    item_code(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.item_code) return;
        frappe.model.set_value(cdt, cdn, "material_type", "MP");
    },
});

function warehouse_role_flags() {
    const roles = frappe.user_roles || [];
    const is_system = roles.includes("System Manager");
    const can_warehouse = is_system
        || roles.includes("Warehouse Manager")
        || roles.includes("Stock Manager");
    const can_engineer = is_system
        || roles.includes("Stock User")
        || roles.includes("Employee")
        || roles.includes("WMS Engineer");
    return { is_system, can_warehouse, can_engineer };
}

function apply_swo_action(frm, action) {
    // Persist the reviewed quantities before the server workflow reloads the document.
    const persist = action === "Approve" && frm.is_dirty() ? frm.save() : Promise.resolve();
    return persist.then(() => frappe.xcall(
        "synarete_wms.synarete_wms.utils.workflow_api.apply_wms_workflow",
        {
            doc: frm.doc,
            action: action,
        }
    ).then(() => frm.reload_doc()));
}

function open_or_create_material_issue(frm) {
    if (frm.doc.material_issue) {
        frappe.db.get_value("WMS Material Issue", frm.doc.material_issue, "docstatus").then((r) => {
            if (r && r.message && cint(r.message.docstatus) === 0) {
                frappe.set_route("Form", "WMS Material Issue", frm.doc.material_issue);
                return;
            }
            create_material_issue_for_work_order(frm);
        });
        return;
    }
    create_material_issue_for_work_order(frm);
}

function create_material_issue_for_work_order(frm) {
    if (
        !frappe.model.can_create("WMS Material Issue")
        && !warehouse_role_flags().can_warehouse
    ) {
        frappe.msgprint({
            title: __("Cannot create Material Issue"),
            indicator: "red",
            message: __(
                "Ask a Stock Manager or Warehouse Manager to issue the stock."
            ),
        });
        return;
    }

    frappe.new_doc("WMS Material Issue", {
        site: frm.doc.site,
        engineer: frm.doc.engineer,
        site_work_order: frm.doc.name,
        material_type: frm.doc.material_type,
    });
}
