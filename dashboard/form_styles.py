INPUT_CLASS = "py-3 px-4 block w-full rounded-xl border border-slate-700 bg-slate-900 text-white placeholder-slate-500 shadow-sm focus:border-lime-400 focus:ring-lime-400 disabled:opacity-50 disabled:pointer-events-none"
TEXTAREA_CLASS = "py-3 px-4 block w-full rounded-xl border border-slate-700 bg-slate-900 text-white placeholder-slate-500 shadow-sm focus:border-lime-400 focus:ring-lime-400 min-h-28"
SELECT_CLASS = "py-3 px-4 pe-9 block w-full rounded-xl border border-slate-700 bg-slate-900 text-white focus:border-lime-400 focus:ring-lime-400"
FILE_CLASS = "block w-full text-sm text-slate-300 file:me-4 file:py-3 file:px-4 file:rounded-xl file:border-0 file:text-sm file:font-semibold file:bg-lime-400 file:text-slate-950 hover:file:bg-lime-300"
CHECKBOX_CLASS = "shrink-0 mt-0.5 border-slate-600 rounded text-lime-400 focus:ring-lime-400 bg-slate-900"

REQUIRED_TEXT_FIELDS = {"phone"}
REQUIRED_TEXT_AUTOCOMPLETE = {
    "phone": "tel",
}


def apply_widget_classes(form):
    for name, field in form.fields.items():
        widget = field.widget
        existing_cls = widget.attrs.get("class", "")
        if widget.__class__.__name__ == "CheckboxInput":
            css_class = CHECKBOX_CLASS
        elif widget.__class__.__name__ in {"Textarea"}:
            css_class = TEXTAREA_CLASS
        elif widget.__class__.__name__ in {"Select", "SelectMultiple"}:
            css_class = SELECT_CLASS
        elif widget.__class__.__name__ in {"ClearableFileInput", "FileInput"}:
            css_class = FILE_CLASS
        else:
            css_class = INPUT_CLASS
        widget.attrs["class"] = f"{css_class} {existing_cls}".strip()
        if getattr(widget, "input_type", "") not in {"checkbox", "file"} and widget.__class__.__name__ not in {"Select", "SelectMultiple"}:
            widget.attrs["placeholder"] = field.label
        if field.required and name in REQUIRED_TEXT_FIELDS:
            widget.attrs["required"] = "required"
            if REQUIRED_TEXT_AUTOCOMPLETE.get(name):
                widget.attrs["autocomplete"] = REQUIRED_TEXT_AUTOCOMPLETE[name]
