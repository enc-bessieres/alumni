from django import forms


class InvitationForm(forms.Form):
    email = forms.EmailField(label="Son adresse e-mail", max_length=254)
    message = forms.CharField(
        label="Un mot de votre part (facultatif)",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Il est ajouté à l'e-mail, sous votre nom.",
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()
