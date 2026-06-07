import django_filters
from .models import Farm

class FarmFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr='icontains', label='Farm Name')
    owner_name = django_filters.CharFilter(lookup_expr='icontains', label='Owner')
    status = django_filters.ChoiceFilter(choices=Farm.STATUS_CHOICES)
    fish_type = django_filters.ChoiceFilter(choices=Farm.FISH_TYPE_CHOICES)
    tonnage_min = django_filters.NumberFilter(field_name='estimated_tonnage', lookup_expr='gte')
    tonnage_max = django_filters.NumberFilter(field_name='estimated_tonnage', lookup_expr='lte')
    class Meta:
        model = Farm
        fields = ['status','fish_type','name','owner_name']
