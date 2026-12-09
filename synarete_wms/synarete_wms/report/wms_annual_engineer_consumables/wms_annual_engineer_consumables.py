import frappe
from frappe import _
from frappe.utils import getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    year = int(filters.get("year") or getdate().year)
    item_code = filters.get("item_code")
    if not item_code:
        return [], []
    columns = [
        {"fieldname":"engineer","label":_("Engineer"),"fieldtype":"Link","options":"Employee","width":150},
        {"fieldname":"engineer_name","label":_("Engineer Name"),"fieldtype":"Data","width":180},
    ]
    months = ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]
    columns.extend({"fieldname":m,"label":_(label),"fieldtype":"Float","width":75} for m,label in zip(months,["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]))
    columns.append({"fieldname":"annual_total","label":_("Annual Total"),"fieldtype":"Float","width":105})
    employees = frappe.get_all("Employee", filters={"status":"Active"}, fields=["name","employee_name"], order_by="employee_name asc")
    rows = frappe.db.sql("""
        SELECT a.engineer, MONTH(a.month_start) AS month_no, SUM(i.qty) AS qty
        FROM `tabWMS Monthly Consumable Allocation` a
        INNER JOIN `tabWMS Monthly Consumable Allocation Item` i ON i.parent=a.name
        WHERE a.docstatus=1 AND YEAR(a.month_start)=%s AND i.item_code=%s
        GROUP BY a.engineer, MONTH(a.month_start)
    """, (year,item_code), as_dict=True)
    lookup={(r.engineer,int(r.month_no)):r.qty for r in rows}
    data=[]
    for emp in employees:
        out={"engineer":emp.name,"engineer_name":emp.employee_name or emp.name}
        out["annual_total"]=0
        for n,m in enumerate(months,1):
            value=lookup.get((emp.name,n),0) or 0
            out[m]=value
            out["annual_total"] += value
        data.append(out)
    return columns,data
