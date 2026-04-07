from unfold.components import BaseComponent, register_component


@register_component
class PlaceholderUserChart(BaseComponent):
    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs)
