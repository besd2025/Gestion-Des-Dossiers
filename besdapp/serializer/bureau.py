from rest_framework import serializers
from besdapp.models.bureau import Bureau


class BureauSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bureau
        fields = ["id", "nom_bureau", "code_bureau"]
