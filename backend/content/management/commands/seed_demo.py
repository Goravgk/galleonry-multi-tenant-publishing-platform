from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import Membership
from content.models import Category, Post, Tag
from tenants.cache import (
    bump_publication_slug_cache_version,
    invalidate_featured_publications,
)
from tenants.context import reset_current_tenant_id, set_current_tenant_id
from tenants.models import Publication

DEMO_PASSWORD = "DemoPass123!"

DEMO_USERS = {
    "owner": {
        "email": "demo@example.com",
        "full_name": "Gorav",
    },
    "editor": {
        "email": "editor@example.com",
        "full_name": "Jai",
    },
}

PUBLICATIONS = [
    {
        "name": "Systems Dispatch",
        "slug": "systems-dispatch",
        "description": (
            "Engineering perspectives on distributed systems, "
            "backend architecture, infrastructure, and software craft."
        ),
        "theme_config": {
            "primary_color": "#2563EB",
            "accent_color": "#1D4ED8",
            "background_color": "#F8FAFC",
            "text_color": "#172033",
            "heading_font": "Inter",
            "body_font": "Inter",
            "surface_tone": "cool-slate",
            "font_pairing": "modern-sans",
            "header_style": "centered",
        },
        "categories": [
            "Backend Engineering",
            "Distributed Systems",
        ],
        "tags": [
            "Architecture",
            "PostgreSQL",
            "Engineering",
        ],
        "posts": [
            {
                "title": "The Quiet Complexity of Multi-Tenant Systems",
                "slug": "complexity-of-multi-tenant-systems",
                "excerpt": (
                    "Why tenant isolation is an architectural "
                    "responsibility rather than a filtering convention."
                ),
                "category": "Backend Engineering",
                "tags": ["Architecture", "PostgreSQL"],
                "days_ago": 12,
                "heading": "Isolation Is a System Property",
                "paragraphs": [
                    "Multi-tenancy looks deceptively simple at first. "
                    "Add a tenant foreign key to each model, filter "
                    "every queryset, and the application appears ready "
                    "to serve multiple organizations.",
                    "The difficult part is ensuring that isolation "
                    "survives forgotten filters, unexpected code paths, "
                    "and future contributors.",
                    "A stronger design combines application-level "
                    "authorization with database-enforced row-level "
                    "security.",
                ],
            },
            {
                "title": "PostgreSQL RLS as a Second Security Boundary",
                "slug": "postgresql-rls-security-boundary",
                "excerpt": (
                    "A practical look at transaction-local tenant "
                    "context and row-level security policies."
                ),
                "category": "Distributed Systems",
                "tags": ["PostgreSQL", "Architecture"],
                "days_ago": 8,
                "heading": "Let the Database Enforce the Boundary",
                "paragraphs": [
                    "Application permissions answer whether a user "
                    "should perform an action. Row-level security "
                    "answers which records a database session can access.",
                    "A transaction-local setting such as "
                    "app.current_tenant_id gives database policies "
                    "the context required to evaluate tenant access.",
                    "Using set_config with its third argument set to "
                    "true prevents tenant context from leaking into "
                    "later transactions.",
                ],
            },
            {
                "title": "Designing APIs Around Explicit Boundaries",
                "slug": "designing-apis-explicit-boundaries",
                "excerpt": (
                    "How predictable authorization, resource ownership, "
                    "and clear API contracts reduce system complexity."
                ),
                "category": "Backend Engineering",
                "tags": ["Engineering", "Architecture"],
                "days_ago": 3,
                "heading": "Make Boundaries Visible",
                "paragraphs": [
                    "A well-designed API makes its security boundaries "
                    "visible. Authentication identifies the caller, "
                    "authorization establishes their capabilities, "
                    "and database policies enforce record isolation.",
                    "Keeping these responsibilities separate makes "
                    "systems easier to reason about and test.",
                    "The goal is to put each important guarantee at "
                    "the layer best equipped to enforce it.",
                ],
            },
        ],
    },
    {
        "name": "Studio Notes",
        "slug": "studio-notes",
        "description": (
            "A journal about thoughtful interfaces, product decisions, "
            "visual systems, and the details behind good design."
        ),
        "theme_config": {
            "primary_color": "#C26B48",
            "accent_color": "#9A4E30",
            "background_color": "#FBF7F2",
            "text_color": "#302820",
            "heading_font": "Lora",
            "body_font": "Inter",
            "surface_tone": "warm-paper",
            "font_pairing": "editorial-serif",
            "header_style": "centered",
        },
        "categories": [
            "Visual Design",
            "Product Thinking",
        ],
        "tags": [
            "Design Systems",
            "Typography",
            "Product Craft",
        ],
        "posts": [
            {
                "title": "The Value of a Deliberate Design System",
                "slug": "value-of-a-deliberate-design-system",
                "excerpt": "A design system is more than reusable components.",
                "category": "Visual Design",
                "tags": ["Design Systems", "Typography"],
                "days_ago": 11,
                "heading": "Consistency Without Uniformity",
                "paragraphs": [
                    "A design system is often introduced as a way "
                    "to make interfaces consistent. But consistency "
                    "is only the beginning.",
                    "The deeper value comes from giving teams a "
                    "shared vocabulary for spacing, hierarchy, "
                    "typography, and interaction.",
                    "Good systems leave room for expression while "
                    "making everyday design decisions easier.",
                ],
            },
            {
                "title": "Typography Is an Interface Decision",
                "slug": "typography-is-an-interface-decision",
                "excerpt": "How type choices influence the reading experience.",
                "category": "Visual Design",
                "tags": ["Typography", "Design Systems"],
                "days_ago": 6,
                "heading": "Type Shapes the Reading Experience",
                "paragraphs": [
                    "Typography is not decoration applied after "
                    "an interface has been designed. It is one of "
                    "the materials from which the interface is built.",
                    "Line length, font weight, contrast, and vertical "
                    "rhythm influence how information is understood.",
                    "A thoughtful type system makes content feel "
                    "intentional before a reader notices the font.",
                ],
            },
            {
                "title": "Small Product Details, Lasting Impressions",
                "slug": "small-product-details-lasting-impressions",
                "excerpt": "Why small interaction decisions communicate product quality.",
                "category": "Product Thinking",
                "tags": ["Product Craft", "Design Systems"],
                "days_ago": 2,
                "heading": "Care Is Visible in the Details",
                "paragraphs": [
                    "People notice products through hundreds of "
                    "small interactions: a useful empty state, "
                    "a reassuring save indicator, or a keyboard shortcut.",
                    "Individually these details seem minor. Together "
                    "they create a feeling of reliability.",
                    "Craft is often the result of consistently "
                    "making small decisions with care.",
                ],
            },
        ],
    },
    {
        "name": "Field Notes",
        "slug": "field-notes",
        "description": (
            "Minimalist essays on culture, everyday observations, "
            "creative practice, and finding meaning in ordinary things."
        ),
        "theme_config": {
            "primary_color": "#536B5C",
            "accent_color": "#3D5245",
            "background_color": "#F5F5EF",
            "text_color": "#262B27",
            "heading_font": "Newsreader",
            "body_font": "Inter",
            "surface_tone": "sage-paper",
            "font_pairing": "editorial-serif",
            "header_style": "centered",
        },
        "categories": [
            "Everyday Culture",
            "Creative Practice",
        ],
        "tags": [
            "Observation",
            "Writing",
            "Slow Living",
        ],
        "posts": [
            {
                "title": "Learning to Notice Ordinary Things",
                "slug": "learning-to-notice-ordinary-things",
                "excerpt": "On attention and the importance of noticing everyday life.",
                "category": "Everyday Culture",
                "tags": ["Observation", "Slow Living"],
                "days_ago": 14,
                "heading": "Attention Changes the Ordinary",
                "paragraphs": [
                    "Most days pass through familiar patterns. "
                    "The same streets, the same morning routines, "
                    "the same small interruptions.",
                    "Familiarity does not make these moments empty. "
                    "Often it simply means we have stopped looking closely.",
                    "Attention is a quiet creative practice. It gives "
                    "ordinary experiences room to become interesting again.",
                ],
            },
            {
                "title": "A Creative Practice Without an Audience",
                "slug": "creative-practice-without-an-audience",
                "excerpt": "Making things privately and creating without performance.",
                "category": "Creative Practice",
                "tags": ["Writing", "Slow Living"],
                "days_ago": 7,
                "heading": "Make Something Before You Share It",
                "paragraphs": [
                    "Creative work can become difficult when every idea "
                    "is immediately imagined as something to publish.",
                    "A private practice creates room for experiments "
                    "that do not need to justify themselves.",
                    "Not everything needs an audience. Some work "
                    "is valuable because it helps us understand "
                    "what we think.",
                ],
            },
            {
                "title": "The Beauty of Leaving Room",
                "slug": "the-beauty-of-leaving-room",
                "excerpt": "An essay on simplicity, restraint, and empty space.",
                "category": "Everyday Culture",
                "tags": ["Observation", "Writing"],
                "days_ago": 1,
                "heading": "Not Everything Needs to Be Filled",
                "paragraphs": [
                    "We often respond to empty space by adding "
                    "something. Another task, another object, "
                    "another sentence.",
                    "Yet space can be useful in its own right. "
                    "It gives ideas room to settle and attention "
                    "a chance to recover.",
                    "Restraint is not the absence of intention. "
                    "Sometimes it is the clearest expression of it.",
                ],
            },
        ],
    },
]
def make_tiptap_content(heading, paragraphs):
    content = [
        {
            "type": "heading",
            "attrs": {"level": 2},
            "content": [{"type": "text", "text": heading}],
        }
    ]
    for paragraph in paragraphs:
        content.append(
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": paragraph}],
            }
        )
    content.append(
        {
            "type": "bulletList",
            "content": [
                {
                    "type": "listItem",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Thoughtful decisions create better systems.",
                                }
                            ],
                        }
                    ],
                },
                {
                    "type": "listItem",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Clarity compounds over time.",
                                }
                            ],
                        }
                    ],
                },
            ],
        }
    )
    return {"type": "doc", "content": content}


def make_html_content(heading, paragraphs):
    body_paragraphs = "".join(f"<p>{p}</p>" for p in paragraphs)
    return (
        f"<h2>{heading}</h2>"
        f"{body_paragraphs}"
        "<ul>"
        "<li><p>Thoughtful decisions create better systems.</p></li>"
        "<li><p>Clarity compounds over time.</p></li>"
        "</ul>"
    )


class Command(BaseCommand):
    help = "Idempotently seed demo users, publications, taxonomies, and published posts."

    def handle(self, *args, **options):
        self.validate_schema()
        User = get_user_model()

        self.stdout.write(
            self.style.MIGRATE_HEADING(
                "Seeding Multi-Tenant Publishing Platform demo data..."
            )
        )

        owner = self.get_or_create_user(User, DEMO_USERS["owner"])
        editor = self.get_or_create_user(User, DEMO_USERS["editor"])

        total_posts = 0

        for publication_data in PUBLICATIONS:
            publication = self.create_publication(owner, publication_data)
            self.create_membership(owner, publication, "owner")

            allowed_user_ids = [owner.id]
            if publication.slug == "systems-dispatch":
                self.create_membership(editor, publication, "editor")
                allowed_user_ids.append(editor.id)

            Membership.objects.filter(publication=publication).exclude(
                user_id__in=allowed_user_ids
            ).delete()

            total_posts += self.seed_publication_content(
                publication=publication,
                owner=owner,
                publication_data=publication_data,
            )
            bump_publication_slug_cache_version(publication.slug)

        invalidate_featured_publications()

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS("Demo seed completed successfully!")
        )
        self.stdout.write("Users: 2")
        self.stdout.write(f"Publications: {len(PUBLICATIONS)}")
        self.stdout.write(f"Published articles: {total_posts}")
        self.stdout.write("")
        self.stdout.write("Demo credentials:")
        self.stdout.write("Owner: demo@example.com")
        self.stdout.write("Editor: editor@example.com")
        self.stdout.write(f"Password: {DEMO_PASSWORD}")
    
    def validate_schema(self):
        required_fields = {
            Publication: [
                "name",
                "slug",
                "description",
                "owner",
                "theme_config",
            ],
            Membership: [
                "user",
                "publication",
                "role",
            ],
            Category: [
                "tenant",
                "name",
                "slug",
            ],
            Tag: [
                "tenant",
                "name",
                "slug",
            ],
            Post: [
                "tenant",
                "title",
                "slug",
                "content_json",
                "content_html",
                "status",
                "published_at",
            ],
        }

        errors = []
        for model, fields in required_fields.items():
            for field_name in fields:
                try:
                    model._meta.get_field(field_name)
                except Exception:
                    errors.append(f"{model.__name__}.{field_name}")

        if errors:
            raise CommandError(
                "Your models do not match the seed command assumptions.\n"
                "Missing fields:\n- "
                + "\n- ".join(errors)
            )
    def get_or_create_user(self, User, data):
        email = data["email"]

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "full_name": data["full_name"],
            },
        )

        user.full_name = data["full_name"]
        user.set_password(DEMO_PASSWORD)

        if hasattr(user, "is_active"):
            user.is_active = True

        user.save()

        action = "Created" if created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(f"✓ {action} user: {email}")
        )
        return user

    def create_publication(self, owner, data):
        defaults = {
            "name": data["name"],
            "description": data["description"],
            "owner": owner,
            "theme_config": data["theme_config"],
        }
        if hasattr(Publication, "is_active"):
            defaults["is_active"] = True

        publication, created = Publication.objects.update_or_create(
            slug=data["slug"],
            defaults=defaults,
        )

        action = "Created" if created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(f"✓ {action} publication: {publication.name}")
        )
        return publication

    def create_membership(self, user, publication, role):
        membership_field = Membership._meta.get_field("role")
        valid_roles = dict(membership_field.flatchoices)
        matched_role = None

        for value in valid_roles:
            if str(value).lower() == role.lower():
                matched_role = value
                break

        if matched_role is None:
            raise CommandError(
                f"Membership role '{role}' does not exist. "
                f"Available roles: {list(valid_roles.keys())}"
            )

        Membership.objects.update_or_create(
            user=user,
            publication=publication,
            defaults={"role": matched_role},
        )

    def set_tenant_context(self, publication_id):
        if not connection.in_atomic_block:
            raise RuntimeError(
                "Tenant context requires an active atomic transaction."
            )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT set_config('app.current_tenant_id', %s, true);",
                [str(publication_id)],
            )

    def create_categories(self, publication, names):
        categories = {}
        for name in names:
            category_slug = slugify(name)
            category, _ = Category.objects.update_or_create(
                tenant=publication,
                slug=category_slug,
                defaults={"name": name},
            )
            categories[name] = category
        return categories

    def create_tags(self, publication, names):
        tags = {}
        for name in names:
            tag_slug = slugify(name)
            tag, _ = Tag.objects.update_or_create(
                tenant=publication,
                slug=tag_slug,
                defaults={"name": name},
            )
            tags[name] = tag
        return tags

    def seed_publication_content(self, publication, owner, publication_data):
        token = set_current_tenant_id(publication.id)
        try:
            with transaction.atomic():
                self.set_tenant_context(publication.id)
                categories = self.create_categories(
                    publication,
                    publication_data["categories"],
                )
                tags = self.create_tags(
                    publication,
                    publication_data["tags"],
                )
                created_posts = self.create_posts(
                    publication=publication,
                    author=owner,
                    post_data=publication_data["posts"],
                    categories=categories,
                    tags=tags,
                )

                seeded_post_slugs = [p["slug"] for p in publication_data["posts"]]
                Post.objects.filter(tenant=publication).exclude(
                    slug__in=seeded_post_slugs
                ).delete()

                seeded_cat_slugs = [slugify(c) for c in publication_data["categories"]]
                Category.objects.filter(tenant=publication).exclude(
                    slug__in=seeded_cat_slugs
                ).delete()

                seeded_tag_slugs = [slugify(t) for t in publication_data["tags"]]
                Tag.objects.filter(tenant=publication).exclude(
                    slug__in=seeded_tag_slugs
                ).delete()
        finally:
            reset_current_tenant_id(token)

        self.stdout.write(
            self.style.SUCCESS(
                f"✓ {publication.name}: "
                f"{len(categories)} categories, "
                f"{len(tags)} tags, "
                f"{created_posts} articles"
            )
        )
        return created_posts

    def create_posts(self, publication, author, post_data, categories, tags):
        created_or_updated = 0

        for item in post_data:
            published_at = timezone.now() - timedelta(days=item["days_ago"])
            content_json = make_tiptap_content(
                item["heading"],
                item["paragraphs"],
            )
            content_html = make_html_content(
                item["heading"],
                item["paragraphs"],
            )

            defaults = {
                "title": item["title"],
                "content_json": content_json,
                "content_html": content_html,
                "status": Post.Status.PUBLISHED,
                "published_at": published_at,
            }

            try:
                Post._meta.get_field("excerpt")
            except Exception:
                pass
            else:
                defaults["excerpt"] = item["excerpt"]

            try:
                Post._meta.get_field("author")
            except Exception:
                pass
            else:
                defaults["author"] = author

            try:
                category_field = Post._meta.get_field("category")
            except Exception:
                category_field = None

            if category_field and category_field.many_to_one:
                defaults["category"] = categories[item["category"]]

            post, created = Post.objects.update_or_create(
                tenant=publication,
                slug=item["slug"],
                defaults=defaults,
            )

            if category_field and category_field.many_to_many:
                post.category.set([categories[item["category"]]])

            try:
                categories_field = Post._meta.get_field("categories")
            except Exception:
                categories_field = None

            if categories_field and categories_field.many_to_many:
                post.categories.set([categories[item["category"]]])

            try:
                tags_field = Post._meta.get_field("tags")
            except Exception:
                tags_field = None

            if tags_field and tags_field.many_to_many:
                through_model = tags_field.remote_field.through
                through_fields = {f.name for f in through_model._meta.fields}
                if "tenant" in through_fields:
                    post.tags.set(
                        [tags[tag_name] for tag_name in item["tags"]],
                        through_defaults={"tenant": publication},
                    )
                else:
                    post.tags.set([tags[tag_name] for tag_name in item["tags"]])


            created_or_updated += 1
            action = "Created" if created else "Updated"
            self.stdout.write(f"    {action}: {post.title}")

        return created_or_updated
