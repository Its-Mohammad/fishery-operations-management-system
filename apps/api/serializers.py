from rest_framework import serializers
from apps.farms.models import Farm, HarvestLog
from apps.accounts.models import User

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id','username','first_name','last_name','role','display_name']

class FarmListSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    fish_type_display = serializers.CharField(source='get_fish_type_display', read_only=True)
    progress = serializers.IntegerField(source='progress_percentage', read_only=True)
    display_reference = serializers.CharField(read_only=True)
    class Meta:
        model = Farm
        fields = ['id','reference_number','display_reference','contract_number','name','owner_name','location','fish_type','fish_type_display','estimated_tonnage','status','status_display','progress','created_by','created_at','latitude','longitude']

class FarmDetailSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    class Meta:
        model = Farm
        fields = '__all__'

class HarvestLogSerializer(serializers.ModelSerializer):
    logged_by = UserSerializer(read_only=True)
    class Meta:
        model = HarvestLog
        fields = '__all__'
