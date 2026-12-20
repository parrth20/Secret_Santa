"""REST API.

Rules every view follows:
- Non-members get 404, so they can't even tell a group exists.
- Nobody can read another person's assignment. The only way to see one is
  /my-assignment, which shows your own.
"""
from django.contrib.auth import authenticate, password_validation
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.urls import path
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import services
from .models import Assignment, Exclusion, Group, Membership

# ---------- serializers (input checks + output shape) ----------


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    name = serializers.CharField(max_length=150)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value


class GroupSerializer(serializers.ModelSerializer):
    is_organizer = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ["id", "name", "budget_amount", "currency", "exchange_date", "draw_at",
                  "status", "invite_token", "is_organizer"]
        read_only_fields = ["status", "invite_token"]

    def get_is_organizer(self, group):
        return group.organizer_id == self.context["request"].user.id


class MeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membership
        fields = ["id", "wishlist", "address"]
        read_only_fields = ["id"]


class PairSerializer(serializers.Serializer):
    a = serializers.IntegerField()
    b = serializers.IntegerField()


# ---------- helpers ----------


def my_membership(request, group_id):
    """The caller's active membership in this group, or 404."""
    return get_object_or_404(
        Membership.objects.select_related("group"), group_id=group_id, user=request.user, active=True
    )


def error(message, status):
    return Response({"detail": message}, status=status)


def is_organizer(membership):
    return membership.group.organizer_id == membership.user_id


# ---------- auth ----------


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    user = User.objects.create_user(
        username=d["email"], email=d["email"], password=d["password"], first_name=d["name"]
    )
    return Response({"token": Token.objects.create(user=user).key}, status=201)


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    email = str(request.data.get("email", "")).lower()
    user = authenticate(username=email, password=request.data.get("password", ""))
    if user is None:
        return error("Wrong email or password.", 400)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key})


# ---------- groups ----------


@api_view(["GET", "POST"])
def groups(request):
    ctx = {"request": request}
    if request.method == "POST":
        s = GroupSerializer(data=request.data, context=ctx)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            group = s.save(organizer=request.user)
            Membership.objects.create(group=group, user=request.user)  # organizer takes part too
        return Response(s.data, status=201)
    mine = Group.objects.filter(memberships__user=request.user, memberships__active=True)
    return Response(GroupSerializer(mine.order_by("-created_at"), many=True, context=ctx).data)


@api_view(["GET", "PATCH"])
def group_detail(request, group_id):
    m = my_membership(request, group_id)
    ctx = {"request": request}
    if request.method == "PATCH":
        if not is_organizer(m):
            return error("Only the organizer can do this.", 403)
        s = GroupSerializer(m.group, data=request.data, partial=True, context=ctx)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)
    return Response(GroupSerializer(m.group, context=ctx).data)


@api_view(["POST"])
def join(request, token):
    group = get_object_or_404(Group, invite_token=token)
    if group.status != Group.Status.OPEN:
        return error("This group has already drawn names.", 409)
    Membership.objects.get_or_create(group=group, user=request.user)
    return Response(GroupSerializer(group, context={"request": request}).data)


@api_view(["GET"])
def members(request, group_id):
    """Names only. Wishlists and addresses stay private."""
    m = my_membership(request, group_id)
    rows = m.group.memberships.filter(active=True).select_related("user").order_by("id")
    return Response([{"id": r.id, "name": r.user.first_name} for r in rows])


@api_view(["GET", "PUT"])
def me(request, group_id):
    """My own wishlist and address in this group."""
    m = my_membership(request, group_id)
    if request.method == "PUT":
        s = MeSerializer(m, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
    return Response(MeSerializer(m).data)


@api_view(["GET", "POST", "DELETE"])
def exclusions(request, group_id):
    """Organizer only. POST/DELETE {"a": member_id, "b": member_id}: a and b can't draw each other.
    DELETE takes a and b as query params (?a=1&b=2)."""
    m = my_membership(request, group_id)
    if not is_organizer(m):
        return error("Only the organizer can do this.", 403)
    group = m.group

    if request.method != "GET":
        if group.status != Group.Status.OPEN:
            return error("Names were already drawn.", 409)
        s = PairSerializer(data=request.data if request.method == "POST" else request.query_params)
        s.is_valid(raise_exception=True)
        a, b = s.validated_data["a"], s.validated_data["b"]
        found = group.memberships.filter(active=True, id__in=[a, b]).count()
        if a == b or found != 2:
            return error("Pick two different members of this group.", 400)
        if request.method == "POST":
            for giver, receiver in [(a, b), (b, a)]:  # stored both ways
                Exclusion.objects.get_or_create(giver_id=giver, receiver_id=receiver)
        else:
            Exclusion.objects.filter(giver_id__in=[a, b], receiver_id__in=[a, b]).delete()

    # Each pair is stored twice; list it once.
    pairs = Exclusion.objects.filter(giver__group=group, giver_id__lt=F("receiver_id"))
    return Response([{"a": e.giver_id, "b": e.receiver_id} for e in pairs.order_by("id")])


@api_view(["POST"])
def draw_names(request, group_id):
    m = my_membership(request, group_id)
    if not is_organizer(m):
        return error("Only the organizer can do this.", 403)
    try:
        services.run_draw(group_id)
    except services.DrawError as e:
        return error(str(e), 409)
    return Response({"status": Group.Status.DRAWN})


@api_view(["GET"])
def my_assignment(request, group_id):
    """Who I give a gift to, with their wishlist and address."""
    m = my_membership(request, group_id)
    a = Assignment.objects.filter(giver=m).select_related("receiver__user").first()
    if a is None:
        return error("Names haven't been drawn yet.", 404)
    r = a.receiver
    return Response({"name": r.user.first_name, "wishlist": r.wishlist, "address": r.address})


@api_view(["POST"])
def remove_member(request, group_id, member_id):
    """Leave the group (yourself), or remove someone (organizer)."""
    m = my_membership(request, group_id)
    target = get_object_or_404(Membership, id=member_id, group_id=group_id, active=True)
    if target.id != m.id and not is_organizer(m):
        return error("Only the organizer can remove other people.", 403)
    if is_organizer(target):
        return error("The organizer can't leave the group.", 409)
    try:
        services.remove_member(target.id)
    except services.DrawError as e:
        return error(str(e), 409)
    return Response(status=204)


urlpatterns = [
    path("auth/register", register),
    path("auth/login", login),
    path("groups", groups),
    path("groups/join/<str:token>", join),
    path("groups/<int:group_id>", group_detail),
    path("groups/<int:group_id>/members", members),
    path("groups/<int:group_id>/members/<int:member_id>/remove", remove_member),
    path("groups/<int:group_id>/me", me),
    path("groups/<int:group_id>/exclusions", exclusions),
    path("groups/<int:group_id>/draw", draw_names),
    path("groups/<int:group_id>/my-assignment", my_assignment),
]
