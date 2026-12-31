"""What the sample data tells: a small festival, one edition over and paid, the next one being prepared.

Only what is written is here; `sample_data` puts it in the app. Every person and every shop is fictional."""

from dataclasses import dataclass
from decimal import Decimal

from app.identity.domain.models.role import Role

EVENT = ("Festival des Lucioles", "🎪")


@dataclass(frozen=True)
class SampleMember:
    key: str
    name: str
    surname: str
    roles: frozenset[Role]


TREASURER = "camille"
PLANNER = "noe"
MEMBERS = [
    SampleMember(TREASURER, "Camille", "Fontaine", frozenset({Role.STAFF, Role.ACCOUNTANT})),
    SampleMember(PLANNER, "Noé", "Lambert", frozenset({Role.STAFF, Role.ORGANIZER})),
    SampleMember("ines", "Inès", "Roche", frozenset({Role.STAFF})),
    SampleMember("malo", "Malo", "Girard", frozenset({Role.STAFF})),
    SampleMember("jeanne", "Jeanne", "Perrin", frozenset({Role.STAFF, Role.COMMUNICATION})),
    SampleMember("sacha", "Sacha", "Vidal", frozenset({Role.STAFF})),
    # They only give a hand.
    SampleMember("lou", "Lou", "Mercier", frozenset({Role.STAFF})),
    SampleMember("tom", "Tom", "Aubry", frozenset({Role.STAFF})),
    SampleMember("aya", "Aya", "Diallo", frozenset({Role.STAFF})),
    SampleMember("remi", "Rémi", "Colas", frozenset({Role.STAFF})),
    SampleMember("salome", "Salomé", "Giraud", frozenset({Role.STAFF})),
    SampleMember("ilan", "Ilan", "Morel", frozenset({Role.STAFF})),
]


@dataclass(frozen=True)
class SampleDepartment:
    key: str
    name: str
    emoji: str
    past_budget: int
    next_budget: int
    chief: str
    deputy: str | None = None


DEPARTMENTS = [
    SampleDepartment("bar", "Bar", "🍹", 900, 1100, "noe", "sacha"),
    SampleDepartment("scene", "Scène et son", "🎵", 1500, 1800, "malo"),
    # Spends more than it has: the budgets then show it.
    SampleDepartment("deco", "Décoration", "🎨", 500, 350, "ines", "jeanne"),
    SampleDepartment("repas", "Restauration", "🍲", 1200, 1400, "sacha"),
    SampleDepartment("accueil", "Accueil et billetterie", "🎟️", 300, 300, "jeanne"),
    SampleDepartment("logistique", "Logistique", "🚚", 800, 900, "noe"),
]

# The types every organization starts with.
PURCHASE, SALE = "Achat de matériel", "Vente"
RENTAL, SERVICE = "Location de matériel", "Prestation de service"

PENDING, VALIDATED, REJECTED = "En attente", "Validé", "Rejeté"  # as every organization has them


@dataclass(frozen=True)
class SampleExpense:
    member: str
    department: str
    type: str
    shop: str
    label: str
    amount: str
    days: int  # before the event for the past edition, before today for the next one
    state: str = VALIDATED
    comment: str = ""
    receipt_amount: str = ""  # what the receipt says, when it is not what is asked for
    is_invoice: bool = False
    is_internal: bool = False

    @property
    def printed_amount(self) -> Decimal:
        return Decimal(self.receipt_amount or self.amount)


PAST_EXPENSES = [
    SampleExpense("noe", "bar", PURCHASE, "Cave du Faubourg", "Boissons et sirops", "312.40", 6),
    SampleExpense("noe", "logistique", RENTAL, "Loca'Benne", "Camion 12 m3", "186.00", 2, is_invoice=True),
    SampleExpense("ines", "deco", PURCHASE, "Bazar du Pont", "Guirlandes et lampions", "148.90", 12),
    SampleExpense("ines", "deco", PURCHASE, "Tissus Mirabelle", "Toiles de coton", "96.50", 15),
    SampleExpense("malo", "scene", RENTAL, "Sono Plus", "Location de la sono", "640.00", 1, is_invoice=True),
    SampleExpense("malo", "scene", PURCHASE, "Brico Vallon", "Câbles et adhésif", "58.35", 4),
    SampleExpense("sacha", "repas", PURCHASE, "Primeur Lafeuille", "Légumes du marché", "274.80", 1),
    SampleExpense(
        "sacha", "repas", PURCHASE, "Primeur Lafeuille", "Courses personnelles", "31.20", 3,
        REJECTED, "Ces courses ne concernent pas le festival",
    ),
    SampleExpense(
        "noe", "logistique", SERVICE, "Assurances du Lac", "Assurance du festival", "210.00", 30,
        is_invoice=True, is_internal=True,
    ),
]  # fmt: skip

NEXT_EXPENSES = [
    # To review. Some deserve a second look: another amount on the receipt, a vague description, a high price.
    SampleExpense("ines", "deco", PURCHASE, "Bazar du Pont", "Lanternes en papier", "87.60", 3, PENDING),
    SampleExpense(
        "sacha", "bar", PURCHASE, "Cave du Faubourg", "Gobelets réutilisables", "54.00", 4,
        PENDING, receipt_amount="45.00",
    ),
    SampleExpense("malo", "scene", PURCHASE, "Brico Vallon", "Divers", "129.99", 5, PENDING),
    SampleExpense(
        "jeanne", "accueil", PURCHASE, "Imprimerie Colvert", "Affiches A3", "76.00", 6, PENDING,
        is_invoice=True,
    ),
    SampleExpense(
        "noe", "logistique", RENTAL, "Loca'Benne", "Remorque, un week-end", "68.00", 7, PENDING,
        is_invoice=True,
    ),
    SampleExpense(
        "ines", "deco", PURCHASE, "Tissus Mirabelle", "Velours bleu nuit, 12 m", "214.00", 8, PENDING,
    ),
    SampleExpense("sacha", "repas", PURCHASE, "Cuisine Pro Occasion", "Grande marmite", "119.00", 9, PENDING),
    SampleExpense(
        "camille", "accueil", PURCHASE, "Papeterie du Quai", "Carnets à souches", "18.40", 10, PENDING,
    ),
    SampleExpense(
        "jeanne", "accueil", PURCHASE, "Papeterie du Quai", "Badges et cordons", "42.75", 11, PENDING,
    ),
    SampleExpense(
        "malo", "scene", RENTAL, "Sono Plus", "Acompte pour la sono", "250.00", 12, PENDING,
        is_invoice=True,
    ),
    # Validated: an expense report can be made for each of them.
    SampleExpense("ines", "deco", PURCHASE, "Bazar du Pont", "Peinture phosphorescente", "63.20", 20),
    SampleExpense("ines", "deco", PURCHASE, "Brico Vallon", "Bois pour l'arche", "92.45", 22),
    SampleExpense("noe", "bar", PURCHASE, "Cave du Faubourg", "Dégustation des sirops", "36.10", 24),
    SampleExpense(
        "malo", "scene", PURCHASE, "Brico Vallon", "Rallonges", "47.80", 18,
        REJECTED, "La photo ne montre pas la date : pouvez-vous la reprendre ?",
    ),
]  # fmt: skip


@dataclass(frozen=True)
class SampleIncome:
    department: str | None
    type: str
    payer: str
    label: str
    amount: str
    days: int
    is_past: bool = True


GRANT = "Subvention"
INCOMES = [
    SampleIncome(None, GRANT, "Mairie de Valbrume", "Subvention de la commune", "1500.00", 45),
    SampleIncome("bar", SALE, "Bar du festival", "Ventes du week-end", "1284.50", 0),
    SampleIncome("deco", SALE, "Stand du festival", "Lampions revendus", "85.00", 0),
    SampleIncome(
        None, GRANT, "Mairie de Valbrume", "Subvention, premier versement", "800.00", 14, is_past=False
    ),
    SampleIncome("bar", SALE, "Bar éphémère", "Soirée de lancement", "236.00", 9, is_past=False),
]


@dataclass(frozen=True)
class SampleTask:
    title: str
    department: str | None
    days: int | None  # from today
    assignee: str | None = None  # a member
    is_done: bool = False
    note: str = ""


TASKS = [
    SampleTask("Réserver le terrain", "logistique", -30, "noe", is_done=True),
    SampleTask("Signer le devis de la sono", "scene", -12, "malo", is_done=True),
    SampleTask(
        "Relancer la mairie pour l'autorisation", "logistique", -3, "noe", note="Appeler plutôt qu'écrire"
    ),
    SampleTask("Envoyer les affiches à l'imprimeur", "accueil", -1, "jeanne"),
    SampleTask("Faire le plan du site", "logistique", 5, "remi"),
    SampleTask("Choisir les menus végétariens", "repas", 10, "sacha"),
    SampleTask("Peindre l'arche d'entrée", "deco", 14, "ines"),
    SampleTask("Commander les fûts", "bar", 21),
    SampleTask("Écrire le discours d'ouverture", None, 40, "camille"),
    SampleTask("Trouver un photographe", "accueil", None),
]


@dataclass(frozen=True)
class SampleMission:
    title: str
    department: str
    days: int  # from the first day of the event
    start: str
    end: str
    place: str
    people_needed: int
    people: tuple[str, ...] = ()  # of the first shift, then of the next ones
    every_minutes: int | None = None


MISSIONS = [
    SampleMission(
        "Montage de la scène", "scene", -1, "09:00", "13:00", "Grande scène", 4, ("malo", "tom", "remi"),
    ),
    SampleMission(
        "Installation des lampions", "deco", -1, "14:00", "18:00", "Tout le site", 3,
        ("ines", "salome", "aya"),
    ),
    SampleMission(
        "Service au bar", "bar", 0, "16:00", "22:00", "Bar", 2, ("sacha", "lou", "ilan"), every_minutes=120
    ),
    SampleMission(
        "Accueil et contrôle des billets", "accueil", 0, "13:00", "19:00", "Entrée", 2, ("jeanne", "aya"),
        every_minutes=180,
    ),
    SampleMission("Préparation du dîner", "repas", 0, "15:00", "19:00", "Cuisine", 4, ("sacha", "lou")),
    SampleMission("Démontage et rangement", "logistique", 1, "10:00", "14:00", "Tout le site", 6, ("noe",)),
]  # fmt: skip

# Name, color, second color, description, meeting point.
TEAMS = [
    (
        "Les Vers luisants",
        "#65a30d",
        "#d9f99d",
        "Discrets le jour, **éblouissants** la nuit.",
        "Sous le grand chêne",
    ),
    ("Les Noctuelles", "#7c3aed", "#ddd6fe", "Elles connaissent chaque sentier du bois.", "Devant la scène"),
    ("Les Étincelles", "#ea580c", "#fed7aa", "Toujours les premières à lancer la danse.", "Près du bar"),
    (
        "Les Feux follets",
        "#0891b2",
        "#a5f3fc",
        "On les croit ici, ils sont **déjà ailleurs**.",
        "Au bord de l'étang",
    ),
]

NEXT_DESCRIPTION = (
    "Deux jours de musique, de lumières et de grandes tablées au bord de l'étang.\n\n"
    "Prévoyez une **lampe de poche** et un vêtement chaud pour la nuit."
)

NEW_INVITEES = [
    ("Ambre", "Tessier"), ("Côme", "Delorme"), ("Diane", "Pichon"),
    ("Eliott", "Marchand"), ("Flora", "Besson"),
    ("Gabin", "Rivière"), ("Héloïse", "Caron"), ("Ismaël", "Benali"),
    ("Judith", "Weber"), ("Kylian", "Masson"),
    ("Lina", "Colin"), ("Mathis", "Hubert"),
]  # fmt: skip

NEXT_SURVEY = {
    "description": "Trois minutes pour nous aider à bien vous recevoir.",
    "pages": [
        {
            "key": "repas",
            "title": "Les repas",
            "questions": [
                {
                    "key": "regime",
                    "label": "Votre régime alimentaire",
                    "type": "radio",
                    "required": True,
                    "options": [
                        {"label": "Je mange de tout", "value": "tout"},
                        {"label": "Végétarien", "value": "vegetarien"},
                        {"label": "Végan", "value": "vegan"},
                    ],
                },
                {"key": "allergie", "label": "Avez-vous une allergie ?", "type": "boolean"},
                {
                    "key": "allergie_detail",
                    "label": "Laquelle ?",
                    "type": "text",
                    "visible_if": {"question_key": "allergie", "operator": "is_true"},
                },
            ],
        },
        {
            "key": "envies",
            "title": "Vos envies",
            "questions": [
                {
                    "key": "ateliers",
                    "label": "Les ateliers qui vous tentent",
                    "type": "checkboxes",
                    "options": [
                        {"label": "Fabriquer un lampion", "value": "lampion"},
                        {"label": "Danse", "value": "danse"},
                        {"label": "Observer les étoiles", "value": "etoiles"},
                    ],
                },
                {"key": "message", "label": "Un mot pour l'équipe ?", "type": "textarea"},
            ],
        },
    ],
}
NEXT_ANSWERS = [
    {"regime": "tout", "allergie": False, "ateliers": ["lampion", "etoiles"], "message": "Hâte d'y être !"},
    {"regime": "vegetarien", "allergie": True, "allergie_detail": "Arachides", "ateliers": ["danse"]},
    {"regime": "tout", "allergie": False, "ateliers": ["etoiles"]},
    {
        "regime": "vegan",
        "allergie": False,
        "ateliers": ["lampion", "danse"],
        "message": "J'apporte ma guitare.",
    },
]
PAST_SURVEY = {
    "description": "Merci d'être venus ! Dites-nous ce que vous en avez pensé.",
    "pages": [
        {
            "key": "avis",
            "questions": [
                {
                    "key": "note",
                    "label": "Votre week-end",
                    "type": "select",
                    "required": True,
                    "options": [
                        {"label": "Inoubliable", "value": "3"},
                        {"label": "Très bien", "value": "2"},
                        {"label": "Mitigé", "value": "1"},
                    ],
                },
                {"key": "suggestion", "label": "Que faut-il changer ?", "type": "textarea"},
            ],
        }
    ],
}
PAST_ANSWERS = [
    {"note": "3", "suggestion": "Rien, surtout pas les lampions."},
    {"note": "2", "suggestion": "Un peu plus d'eau près de la scène."},
    {"note": "3"},
    {"note": "1", "suggestion": "La file du dîner était longue."},
    {"note": "2"},
]

INFORMATION_MAIL = """<mj-body>
  {% if edition.banner %}
  <mj-section padding="0">
    <mj-column><mj-image src="{{ edition.banner }}" alt="{{ edition.name }}" padding="0" /></mj-column>
  </mj-section>
  {% endif %}
  <mj-section>
    <mj-column>
      <mj-text font-size="22px" font-weight="bold">Bonjour {{ first_name }},</mj-text>
      <mj-text>{{ edition.name }}, c'est le {{ edition.date }} ! Voici ce qu'il faut savoir.</mj-text>
      <mj-text>{{ edition.description }}</mj-text>
      <mj-text><strong>Lieu :</strong> {{ edition.lieu }}</mj-text>
      {% if team %}
      <mj-text>Votre équipe : <strong>{{ team.name }}</strong>.
        Rendez-vous {{ team.point_de_rendez_vous }}.</mj-text>
      {% endif %}
      {% if options %}
      <mj-text>Vos options :
        {% for option in options %}{{ option }}{% if not loop.last %}, {% endif %}{% endfor %}.</mj-text>
      {% endif %}
    </mj-column>
  </mj-section>
</mj-body>
"""
INVITATION_MAIL = """<mj-body>
  <mj-section>
    <mj-column>
      <mj-text font-size="22px" font-weight="bold">{{ first_name }}, vous êtes des nôtres ?</mj-text>
      <mj-text>{{ edition.name }} revient le {{ edition.date }}.
        Les places ouvrent d'abord pour vous.</mj-text>
      <mj-button href="{{ ticket_url }}">Prendre mon billet</mj-button>
    </mj-column>
  </mj-section>
</mj-body>
"""
