import frappe
from frappe.model.document import Document

class FakeDataImport(Document):

    def on_submit(self):

        if not self.target_doctype or not self.number_of_records:
            frappe.throw("Target DocType and Number of Records are required")

        self.db_set("status", "In Progress")

        if self.run_in_background:
            frappe.enqueue(
                method=self.run_import_job,
                queue="long",
                timeout=600,
                docname=self.name
            )
        else:
            self.run_import_job(self.name)

    def run_import_job(self, docname):

        doc = frappe.get_doc("Fake Data Import", docname)

        try:
            for i in range(1, doc.number_of_records + 1):
                new_doc = frappe.new_doc(doc.target_doctype)
                doc.fill_and_insert(new_doc, i)

            doc.db_set("status", "Completed")
            doc.db_set("log", f"Created {doc.number_of_records} records")

        except Exception:
            frappe.db.rollback()
            doc.db_set("status", "Failed")
            doc.db_set("log", frappe.get_traceback())

        frappe.db.commit()

    def fill_and_insert(self, doc, index):

        meta = frappe.get_meta(doc.doctype)
        if meta.title_field:
            df = meta.get_field(meta.title_field)
            if df and not doc.get(df.fieldname):
                doc.set(df.fieldname, self.get_dummy_value(df, index))

        for _ in range(15):
            missing = doc._get_missing_mandatory_fields()

            if not missing:
                doc.insert(ignore_permissions=True)
                return

            for fieldname, _ in missing:
                df = meta.get_field(fieldname)
                if not df or df.hidden:
                    continue

                value = self.get_dummy_value(df, index)
                if value is not None:
                    doc.set(fieldname, value)

        frappe.throw(
            f"Unable to auto-fill mandatory fields for {doc.doctype}. "
            f"Remaining: {doc._get_missing_mandatory_fields()}"
        )

    def get_dummy_value(self, df, index):

        if df.fieldtype in ("Data", "Small Text", "Text"):
            if df.unique:
                return f"dummy_{df.fieldname}_{index}_{frappe.generate_hash(6)}"

            if df.fieldname in ("email", "email_id", "email_address"):
                return f"dummy{index}@example.com"

            if df.fieldname in ("phone", "mobile_no"):
                return f"9999999{index:03d}"

            return f"Dummy {df.label or df.fieldname} {index}"


        if df.fieldtype == "Int":
            return index
        if df.fieldtype == "Float":
            return float(index)
        if df.fieldtype == "Currency":
            return 100.0

        if df.fieldtype == "Check":
            return 1

        if df.fieldtype == "Date":
            return frappe.utils.today()
        if df.fieldtype == "Datetime":
            return frappe.utils.now()

        if df.fieldtype == "Select":
            return df.options.split("\n")[0] if df.options else "Default"

        if df.fieldtype == "Link":
            rec = frappe.get_all(df.options, fields=["name"], limit_page_length=1)
            return rec[0].name if rec else None

        return None
