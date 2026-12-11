from django.urls import path

from . import views

app_name = "evenements"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("proposer/", views.proposer, name="proposer"),
    path("mes-propositions/", views.mes_propositions, name="mes_propositions"),
    path("<slug:slug>/", views.detail, name="detail"),
    path("<slug:slug>/inscription/", views.inscription, name="inscription"),
    path("<slug:slug>/agenda.ics", views.agenda_ics, name="agenda_ics"),
]
