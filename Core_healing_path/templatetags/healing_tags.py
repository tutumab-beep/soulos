from django import template

register = template.Library()


@register.filter
def get_stage_log(stages, stage_key):
    """Get the JourneyStage log for a specific stage key."""
    for stage in stages:
        if stage.stage == stage_key:
            return stage.log
    return None


@register.filter
def get_stage_completed_at(stages, stage_key):
    """Get the completed_at timestamp for a specific stage key."""
    for stage in stages:
        if stage.stage == stage_key:
            return stage.completed_at
    return None
