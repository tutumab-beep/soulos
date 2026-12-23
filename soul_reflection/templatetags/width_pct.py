from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def widthpct(context, part, whole):
    """Render `part` as a percentage of `whole`, clamped to 0-100."""
    try:
        whole = int(whole)
        part = int(part)
    except (TypeError, ValueError):
        return "0%"
    if whole <= 0:
        return "0%"
    percent = int(round((part / whole) * 100))
    return f"{max(0, min(100, percent))}%"
