from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Sum, Count
from apps.farms.models import Farm, HarvestLog
from .serializers import FarmListSerializer, FarmDetailSerializer, HarvestLogSerializer

class FarmViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Farm.objects.all().select_related('created_by')
    filterset_fields = ['status','fish_type']
    search_fields = ['name','owner_name','reference_number','contract_number']
    ordering_fields = ['created_at','estimated_tonnage','name']
    def get_serializer_class(self):
        if self.action == 'retrieve': return FarmDetailSerializer
        return FarmListSerializer
    @action(detail=False, methods=['get'])
    def stats(self, request):
        return Response({
            'total': Farm.objects.count(),
            'pending': Farm.objects.filter(status='pending').count(),
            'active': Farm.objects.exclude(status__in=['rejected','completed']).count(),
            'completed': Farm.objects.filter(status='completed').count(),
            'by_status': list(Farm.objects.values('status').annotate(count=Count('id'))),
        })

class HarvestLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HarvestLog.objects.all().select_related('farm','logged_by')
    serializer_class = HarvestLogSerializer
    filterset_fields = ['farm']
