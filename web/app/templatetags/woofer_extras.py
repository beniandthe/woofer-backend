from django import template

register = template.Library()


@register.filter
def get_item(d, key):
    if isinstance(d, dict):
        return d.get(key)
    return None


@register.filter
def starts_with(value, prefix):
    return str(value or "").startswith(str(prefix or ""))


@register.filter
def enum_label(value):
    text = str(value or "").strip().replace("_", " ").lower()
    if not text:
        return ""
    return " ".join(part.capitalize() for part in text.split())
