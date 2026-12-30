from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Sequence, Tuple

from app.schemas import DomainCategory, RiskLevel, RubricCheckResult


@dataclass(frozen=True)
class RubricSlot:
    key: str
    label: str
    importance: Literal["core", "conditional", "optional"]
    default_risk: RiskLevel
    keywords: Tuple[str, ...]
    why_it_matters: str
    question_template: str
    impact_if_unanswered: str
    applicability_hint: Tuple[str, ...] = ()


DOMAIN_RUBRICS: Dict[DomainCategory, List[RubricSlot]] = {
    DomainCategory.BOOKING_APPOINTMENTS: [
        RubricSlot(
            key="user_roles",
            label="User Roles & Access",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("patient", "customer", "staff", "receptionist", "admin", "doctor", "provider", "role", "login", "account", "guest"),
            why_it_matters="Defines who can book, view, manage, or override appointments across locations.",
            question_template="Who can book and manage appointments (self-service guests, registered patients, reception staff, doctors, or clinic admins)?",
            impact_if_unanswered="Authentication, authorization, and dashboard views may need to be rebuilt mid-sprint.",
        ),
        RubricSlot(
            key="booking_availability",
            label="Availability & Slot Rules",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("slot", "availability", "schedule", "calendar", "duration", "buffer", "hours", "capacity", "double booking", "walk-in"),
            why_it_matters="Controls slot lengths, doctor/resource conflicts, buffers, and multi-location schedules.",
            question_template="How should appointment slots be structured (fixed durations, per-doctor calendars, buffer times, and walk-in handling)?",
            impact_if_unanswered="Double-bookings and unusable calendars break the core booking flow.",
        ),
        RubricSlot(
            key="cancellation_rules",
            label="Cancellation Policy",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("cancel", "cancellation", "no-show", "no show", "cutoff", "penalty"),
            why_it_matters="Determines notice windows, slot release behaviour, and no-show handling.",
            question_template="What are the cancellation rules (minimum notice period, who can cancel, and no-show handling)?",
            impact_if_unanswered="Ambiguous state transitions leave slots locked or disputed.",
        ),
        RubricSlot(
            key="rescheduling",
            label="Rescheduling Rules",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("reschedule", "rebook", "modify booking", "change time", "move appointment"),
            why_it_matters="Affects user workflows, notifications, and availability conflict checks.",
            question_template="Should users be able to reschedule existing appointments directly, and how many times or how close to the slot?",
            impact_if_unanswered="Adds unplanned workflow and alert-trigger rework after kickoff.",
        ),
        RubricSlot(
            key="notifications",
            label="Notification Channel & Provider",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("whatsapp", "sms", "email", "notification", "alert", "reminder", "push", "twilio", "meta", "gupshup"),
            why_it_matters="Third-party messaging APIs (especially WhatsApp Business API) require provider selection, template approval, and sender fees.",
            question_template="Which messaging provider and approved templates should be used for reminders/alerts, and who covers ongoing message charges?",
            impact_if_unanswered="Meta/BSP approval delays can slip a next-month launch by 1–3 weeks.",
        ),
        RubricSlot(
            key="payment_handling",
            label="Payments, Deposits & Refunds",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("pay", "payment", "refund", "deposit", "razorpay", "stripe", "upi", "free", "fee", "price", "checkout", "invoice"),
            why_it_matters="Determines whether a payment gateway, refund ledger, and tax invoicing are in scope.",
            question_template="Are appointments paid online in advance (or via deposit), paid in person, or free to book — and what is the refund rule?",
            impact_if_unanswered="Payment gateway onboarding, KYC, and refund flows dramatically alter cost and timeline.",
        ),
        RubricSlot(
            key="time_zones",
            label="Time Zones & Multi-Location Rules",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("timezone", "time zone", "ist", "utc", "multi-clinic", "clinic", "branch", "location", "region"),
            why_it_matters="Ensures reminders fire accurately and staff only see bookings for their assigned location(s).",
            question_template="Are all locations in a single time zone, and should data/staff views be separated per location or pooled centrally?",
            impact_if_unanswered="Wrong reminder timestamps and cross-branch data exposure erode client trust.",
        ),
        RubricSlot(
            key="registration_data",
            label="Registration, Privacy & Compliance",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("register", "signup", "otp", "hipaa", "dpdp", "gdpr", "consent", "privacy", "medical record", "health"),
            why_it_matters="Patient or customer PII introduces consent, retention, and regulatory requirements.",
            question_template="What personal/health fields must be collected at booking, and are any compliance or data-retention standards required?",
            impact_if_unanswered="Collecting unnecessary or unprotected sensitive data creates legal exposure.",
        ),
        RubricSlot(
            key="timeline_design",
            label="Launch Date & Design Specificity",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("2026-", "2027-", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "deadline", "figma", "brand guide", "wireframe"),
            why_it_matters="Replaces subjective phrases like 'clean UI' and 'next month' with testable milestones.",
            question_template="What is the exact target launch date (or milestone date) and do you have brand guidelines, wireframes, or reference apps for the UI?",
            impact_if_unanswered="Subjective expectations trigger repeated design revisions and missed launches.",
        ),
    ],
    DomainCategory.ECOMMERCE_PAYMENTS: [
        RubricSlot(
            key="product_catalogue",
            label="Product Catalogue & Variants",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("product", "catalogue", "catalog", "variant", "size", "color", "sku", "category", "search", "filter"),
            why_it_matters="Determines database modeling, faceted search, and admin entry complexity.",
            question_template="How many products/SKUs are launching initially, and do they require variants (size, colour, weight) or custom options?",
            impact_if_unanswered="Flat vs variant schemas force expensive catalog migrations later.",
        ),
        RubricSlot(
            key="cart",
            label="Cart Behaviour",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("cart", "basket", "bag", "wishlist", "coupon", "discount", "promo"),
            why_it_matters="Defines guest persistence, promo codes, minimum order rules, and quantity limits.",
            question_template="Do shoppers need persistent carts across devices, promo codes/coupons, or wishlist saving?",
            impact_if_unanswered="Checkout logic and pricing rules become incomplete.",
        ),
        RubricSlot(
            key="checkout",
            label="Checkout Flow & Guest Access",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("checkout", "guest checkout", "login", "account", "address", "one-page"),
            why_it_matters="Balances conversion friction against order tracking and repeat-purchase accounts.",
            question_template="Should shoppers be allowed to check out as guests, or is mandatory account registration required?",
            impact_if_unanswered="Impacts authentication scope and conversion flow.",
        ),
        RubricSlot(
            key="payment_gateway",
            label="Payment Gateway & Methods",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("stripe", "razorpay", "paypal", "upi", "cod", "cash on delivery", "card", "payment gateway", "currency"),
            why_it_matters="Merchant KYC, supported currencies, COD verification, and webhooks affect launch readiness.",
            question_template="Which payment gateway and methods are required (e.g., Razorpay/UPI, Stripe/cards, Cash on Delivery) and in which currencies?",
            impact_if_unanswered="Live payments cannot launch without approved merchant accounts and webhook handling.",
        ),
        RubricSlot(
            key="shipping",
            label="Shipping, Delivery & Tracking",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("ship", "shipping", "delivery", "courier", "shiprocket", "fedex", "pickup", "zone", "tracking", "rate"),
            why_it_matters="Determines shipping-rate calculations, serviceability pin codes, and courier APIs.",
            question_template="How will shipping rates and delivery zones be calculated (flat rate, courier API, pickup only, or pin-code checks)?",
            impact_if_unanswered="Incorrect shipping quotes directly hurt unit economics.",
        ),
        RubricSlot(
            key="returns_refunds",
            label="Returns, Refunds & Taxes",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("return", "refund", "exchange", "gst", "tax", "vat", "invoice", "receipt"),
            why_it_matters="Governs post-order workflows, credit notes, GST/VAT invoices, and partial refunds.",
            question_template="What are your return/refund eligibility windows, and must automated tax/GST invoices be generated?",
            impact_if_unanswered="Manual refunds and missing tax invoices block commercial compliance.",
        ),
        RubricSlot(
            key="inventory",
            label="Inventory Management",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("inventory", "stock", "warehouse", "out of stock", "backorder", "low stock"),
            why_it_matters="Prevents overselling and decides whether external ERP sync is needed.",
            question_template="Do you need real-time stock tracking with low-stock alerts, or does inventory sync from an existing spreadsheet/ERP?",
            impact_if_unanswered="Oversold items create fulfillment failures and refund overhead.",
        ),
        RubricSlot(
            key="order_notifications",
            label="Order Notifications",
            importance="conditional",
            default_risk=RiskLevel.LOW,
            keywords=("email", "sms", "whatsapp", "confirmation", "receipt", "tracking alert"),
            why_it_matters="Sets post-purchase messaging channels and customer expectation touchpoints.",
            question_template="Which order lifecycle notifications (email, SMS, WhatsApp) are needed for confirmations, shipping, and refunds?",
            impact_if_unanswered="Increases manual customer support tickets.",
        ),
        RubricSlot(
            key="timeline_design",
            label="Launch Date & Brand Assets",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("2026-", "2027-", "deadline", "figma", "logo", "brand", "copy", "photos"),
            why_it_matters="Confirms readiness of product photography, copywriting, and launch dates.",
            question_template="Are product photos, descriptions, and brand guidelines already prepared, and what is the hard launch date?",
            impact_if_unanswered="Missing content routinely stalls store launches longer than engineering.",
        ),
    ],
    DomainCategory.MOBILE_APPS: [
        RubricSlot(
            key="target_platforms",
            label="Target Platforms & OS Versions",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("ios", "android", "iphone", "ipad", "react native", "flutter", "swift", "kotlin", "cross-platform", "tablet"),
            why_it_matters="Directly dictates tech stack, testing matrix, and store-release timelines.",
            question_template="Must the app launch on both iOS and Android simultaneously, and what minimum OS versions must be supported?",
            impact_if_unanswered="Building native vs cross-platform doubles effort if guessed wrong.",
        ),
        RubricSlot(
            key="user_auth",
            label="User Authentication & Accounts",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("login", "signup", "auth", "oauth", "google sign", "apple sign", "otp", "biometric", "face id", "guest"),
            why_it_matters="Includes Apple Sign-In compliance rules if third-party social login is offered on iOS.",
            question_template="Which sign-in methods are expected (email/password, phone OTP, Google/Apple Sign-In, or guest access)?",
            impact_if_unanswered="App Store review rejects apps lacking compliant auth or account-deletion flows.",
        ),
        RubricSlot(
            key="device_permissions",
            label="Device Permissions & Hardware",
            importance="conditional",
            default_risk=RiskLevel.HIGH,
            keywords=("camera", "gps", "location", "bluetooth", "nfc", "microphone", "contacts", "storage", "sensor", "healthkit", "permission", "background"),
            why_it_matters="Background GPS, camera, or Bluetooth usage demands strict OS permission prompts and store review justification.",
            question_template="Which device capabilities are required (camera, foreground/background GPS, sensors, contacts), and how should permission denials behave?",
            impact_if_unanswered="Improper background permissions trigger immediate Play Store / App Store rejections.",
        ),
        RubricSlot(
            key="offline_behaviour",
            label="Offline Behaviour & Sync",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("offline", "sync", "cache", "local storage", "no internet", "conflict"),
            why_it_matters="Local queueing and conflict resolution dramatically increase engineering complexity.",
            question_template="Should users be able to use core features offline with automatic background sync when connectivity returns?",
            impact_if_unanswered="Retrofit offline support requires re-architecting the local data layer.",
        ),
        RubricSlot(
            key="notifications",
            label="Push & In-App Notifications",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("push", "notification", "fcm", "apns", "alert", "reminder", "badge"),
            why_it_matters="Needs APNs/FCM setup, quiet hours, and user opt-in settings.",
            question_template="Which push notification events are required, and should users configure quiet hours or granular notification preferences?",
            impact_if_unanswered="Missing notification preferences lead to high app uninstall rates.",
        ),
        RubricSlot(
            key="backend_integration",
            label="Backend API & Existing Systems",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("api", "backend", "supabase", "firebase", "rest", "graphql", "database", "server", "existing"),
            why_it_matters="Clarifies whether a brand-new backend must be built or an existing API already exists.",
            question_template="Will the app connect to an existing backend/API, or should we build and host the backend, database, and admin tools from scratch?",
            impact_if_unanswered="Hidden backend work can double total sprint scope.",
        ),
        RubricSlot(
            key="store_release",
            label="App Store Accounts & Release",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("app store", "play store", "testflight", "publish", "deploy", "store listing", "developer account"),
            why_it_matters="Apple Developer and Google Play verification can take days to weeks.",
            question_template="Do you already have active Apple Developer and Google Play Console organization accounts ready for submission?",
            impact_if_unanswered="Account verification delays can block public release despite finished code.",
        ),
        RubricSlot(
            key="monetization",
            label="Monetization & In-App Purchases",
            importance="conditional",
            default_risk=RiskLevel.HIGH,
            keywords=("subscription", "in-app purchase", "iap", "free", "freemium", "ads", "paid", "pricing", "trial"),
            why_it_matters="Digital subscriptions on iOS/Android generally require store billing with commission rules.",
            question_template="Will the app be free, ad-supported, or include subscriptions/in-app purchases?",
            impact_if_unanswered="Store billing integration and policy rules affect revenue and architecture.",
        ),
        RubricSlot(
            key="analytics_timeline",
            label="Analytics, Crash Reporting & Timeline",
            importance="optional",
            default_risk=RiskLevel.LOW,
            keywords=("analytics", "sentry", "crashlytics", "mixpanel", "deadline", "launch", "2026-", "2027-"),
            why_it_matters="Ensures production stability visibility and realistic store-review buffer.",
            question_template="Do you need analytics/crash monitoring configured, and what is your target beta vs public store release date?",
            impact_if_unanswered="Unmonitored mobile crashes reduce app store ratings rapidly.",
        ),
    ],
    DomainCategory.WEB_SOFTWARE: [
        RubricSlot(
            key="user_roles",
            label="User Roles & Permissions",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("role", "admin", "teacher", "student", "faculty", "staff", "manager", "rbac", "permission", "member", "owner"),
            why_it_matters="Controls data visibility, approval flows, and route-level authorization.",
            question_template="Which distinct user roles exist in the system, and what actions can each role create, view, edit, or delete?",
            impact_if_unanswered="Flat permissions cause security leaks or heavy refactoring of database policies.",
        ),
        RubricSlot(
            key="authentication",
            label="Authentication & SSO",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("login", "signup", "sso", "oauth", "mfa", "2fa", "password", "auth", "invite"),
            why_it_matters="Enterprise SSO/MFA differs substantially from simple email/password auth.",
            question_template="How should users sign in (email/password, magic link, Google/Microsoft SSO, or admin-created invites), and is MFA required?",
            impact_if_unanswered="Enterprise authentication surprises easily derail delivery estimates.",
        ),
        RubricSlot(
            key="core_workflows",
            label="Core Workflows & Edge Cases",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("workflow", "attendance", "grade", "report", "dashboard", "export", "csv", "pdf", "approval", "crud", "search"),
            why_it_matters="Specifies the concrete state transitions and outputs the software must support.",
            question_template="Which 3–5 end-to-end workflows must work in v1 (including reporting, exports, or approval steps)?",
            impact_if_unanswered="Developers risk shipping screens that miss real operational steps.",
        ),
        RubricSlot(
            key="data_storage",
            label="Data Model & Migration",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("database", "postgres", "mysql", "mongodb", "supabase", "import", "excel", "migration", "backup", "legacy"),
            why_it_matters="Existing spreadsheets or legacy databases add ETL/cleanup work.",
            question_template="Will data start fresh or must existing records (Excel/CSV/legacy DB) be imported and cleaned?",
            impact_if_unanswered="Dirty legacy imports commonly consume 20–30% of launch time.",
        ),
        RubricSlot(
            key="integrations",
            label="External Integrations & APIs",
            importance="conditional",
            default_risk=RiskLevel.HIGH,
            keywords=("api", "webhook", "slack", "erp", "crm", "email", "sms", "whatsapp", "payment", "stripe", "razorpay", "zapier"),
            why_it_matters="External dependencies bring rate limits, credentials, and vendor approval risk.",
            question_template="Which external services or APIs must integrate in v1, and do you have sandbox/production credentials ready?",
            impact_if_unanswered="Missing API access blocks end-to-end testing.",
        ),
        RubricSlot(
            key="hosting_deployment",
            label="Hosting, Security & Deployment",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("host", "hosting", "aws", "vercel", "render", "cloud", "on-prem", "ssl", "gdpr", "soc2", "security", "audit"),
            why_it_matters="Clarifies cloud ownership, compliance constraints, and expected traffic scale.",
            question_template="Where will the system be hosted (client cloud account, managed PaaS, or on-premise), and are there security/compliance mandates?",
            impact_if_unanswered="Infrastructure and compliance reviews can stall go-live.",
        ),
        RubricSlot(
            key="non_functional",
            label="Scale, Performance & Responsiveness",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("users", "concurrent", "scale", "responsive", "mobile", "tablet", "desktop", "browser", "latency", "sla"),
            why_it_matters="Shapes caching, pagination, responsive breakpoints, and database sizing.",
            question_template="Roughly how many active/concurrent users are expected at launch, and must it support mobile browsers as well as desktop?",
            impact_if_unanswered="Under-provisioned designs fail under peak usage (e.g., exam results day).",
        ),
        RubricSlot(
            key="timeline_acceptance",
            label="Timeline, Budget & Success Criteria",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("deadline", "launch", "budget", "milestone", "phase", "mvp", "2026-", "2027-", "accept"),
            why_it_matters="Anchors phased MVP cuts and clear sign-off criteria.",
            question_template="What is your target launch date, approximate budget band, and measurable criteria for v1 acceptance?",
            impact_if_unanswered="Without phased MVP scope, projects drift indefinitely.",
        ),
    ],
    DomainCategory.BUSINESS_SERVICE: [
        RubricSlot(
            key="pages_sitemap",
            label="Pages, Sitemap & Audience",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("page", "home", "about", "service", "pricing", "blog", "portfolio", "case study", "sitemap", "audience", "landing"),
            why_it_matters="Defines total page count, conversion funnels, and information architecture.",
            question_template="Which exact pages/sections are required in v1, and who is the primary target visitor?",
            impact_if_unanswered="Open-ended page counts cause unbounded design and copy work.",
        ),
        RubricSlot(
            key="content_assets",
            label="Brand Assets & Copy Ownership",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("copy", "content", "logo", "brand", "photo", "image", "video", "guideline", "typography", "palette", "figma"),
            why_it_matters="Clarifies who writes copy and supplies licensed photography/branding.",
            question_template="Are final logos, brand guidelines, copywriting, and photos provided by your team, or should content creation be scoped?",
            impact_if_unanswered="Missing copy is the #1 blocker for business website launches.",
        ),
        RubricSlot(
            key="lead_capture",
            label="Lead Capture, Forms & CRM",
            importance="core",
            default_risk=RiskLevel.HIGH,
            keywords=("form", "contact", "lead", "quote", "inquiry", "crm", "hubspot", "zoho", "email", "calendly", "whatsapp", "chat"),
            why_it_matters="Connects site traffic to actual business revenue workflows.",
            question_template="How should inquiries be captured and routed (contact form email, WhatsApp CTA, booking widget, or CRM integration)?",
            impact_if_unanswered="Broken lead routing wastes paid acquisition spend.",
        ),
        RubricSlot(
            key="cms_editing",
            label="CMS & Self-Editing",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("cms", "wordpress", "webflow", "sanity", "strapi", "blog", "edit", "update content", "admin"),
            why_it_matters="Determines whether a static build suffices or a headless CMS is needed.",
            question_template="Will your team need to edit text, publish blog posts, or update case studies without a developer?",
            impact_if_unanswered="Hard-coded sites force ongoing developer tickets for tiny edits.",
        ),
        RubricSlot(
            key="seo_analytics",
            label="SEO, Languages & Analytics",
            importance="conditional",
            default_risk=RiskLevel.MEDIUM,
            keywords=("seo", "analytics", "ga4", "pixel", "meta", "sitemap", "schema", "multilingual", "language", "tamil", "hindi"),
            why_it_matters="Shapes metadata, localization, performance targets, and conversion tracking.",
            question_template="Which SEO requirements, analytics tools (e.g., GA4), or additional languages are needed at launch?",
            impact_if_unanswered="Retrofitting localization or SEO URLs risks losing search rankings.",
        ),
        RubricSlot(
            key="domain_hosting",
            label="Domain, Hosting & Email",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("domain", "dns", "hosting", "ssl", "cloudflare", "vercel", "netlify", "email"),
            why_it_matters="Clarifies domain ownership and ongoing hosting responsibility.",
            question_template="Do you already own the domain and hosting account, and is custom domain email already set up?",
            impact_if_unanswered="DNS propagation and account handoffs delay go-live.",
        ),
        RubricSlot(
            key="legal_accessibility",
            label="Legal Pages & Accessibility",
            importance="conditional",
            default_risk=RiskLevel.LOW,
            keywords=("privacy policy", "terms", "cookie", "wcag", "accessibility", "gdpr", "disclaimer"),
            why_it_matters="Required in regulated industries (legal, finance, healthcare) and EU/global traffic.",
            question_template="Are privacy policy, terms of service, cookie consent, or WCAG accessibility compliance required?",
            impact_if_unanswered="Regulatory disclaimers missing on launch can pose liability.",
        ),
        RubricSlot(
            key="timeline_budget",
            label="Target Launch Date & Revisions",
            importance="core",
            default_risk=RiskLevel.MEDIUM,
            keywords=("deadline", "launch", "date", "2026-", "2027-", "revision", "budget", "milestone"),
            why_it_matters="Sets explicit review cycles and launch commitments.",
            question_template="What is your exact launch date, and how many design revision rounds should be included?",
            impact_if_unanswered="Unlimited revisions stall fixed-price web projects.",
        ),
    ],
}


_DOMAIN_KEYWORDS: Dict[DomainCategory, Tuple[str, ...]] = {
    DomainCategory.BOOKING_APPOINTMENTS: (
        "booking", "book ", "appointment", "clinic", "doctor", "salon", "slot",
        "reservation", "schedule", "calendar", "patient", "dentist", "hospital", "consultation",
    ),
    DomainCategory.ECOMMERCE_PAYMENTS: (
        "e-commerce", "ecommerce", "store", "shop", "cart", "checkout", "product",
        "sku", "shipping", "inventory", "razorpay", "stripe", "catalog", "catalogue",
        "marketplace", "order", "delivery app", "food delivery", "restaurant",
    ),
    DomainCategory.MOBILE_APPS: (
        "mobile app", "ios", "android", "iphone", "flutter", "react native",
        "play store", "app store", "push notification", "offline mode", "gps",
        "habit tracker", "fitness app", "wearable",
    ),
    DomainCategory.BUSINESS_SERVICE: (
        "business website", "company website", "agency website", "law firm",
        "landing page", "portfolio", "brochure", "corporate site", "consultancy",
        "lead generation", "about us", "marketing site", "advisory",
    ),
    DomainCategory.WEB_SOFTWARE: (
        "dashboard", "saas", "management system", "portal", "erp", "crm",
        "college", "university", "school", "lms", "internal tool", "workflow",
        "platform", "web app", "admin panel", "analytics tool",
    ),
}


def detect_domain(raw_text: str) -> DomainCategory:
    text = raw_text.lower()
    scores: Dict[DomainCategory, int] = {cat: 0 for cat in DomainCategory}
    for cat, kws in _DOMAIN_KEYWORDS.items():
        for kw in kws:
            if kw in text:
                scores[cat] += 2 if " " in kw.strip() else 1
    # Boost specific vertical signals over generic web_software words like "platform"
    if any(w in text for w in ("clinic", "appointment", "booking", "reservation", "salon")):
        scores[DomainCategory.BOOKING_APPOINTMENTS] += 3
    if any(w in text for w in ("ecommerce", "e-commerce", "storefront", "checkout", "cart", "shipping", "food delivery")):
        scores[DomainCategory.ECOMMERCE_PAYMENTS] += 3
    if any(w in text for w in ("ios", "android", "flutter", "react native", "mobile app")):
        scores[DomainCategory.MOBILE_APPS] += 3
    if any(w in text for w in ("business website", "law firm", "legal advisory", "corporate website", "landing page")):
        scores[DomainCategory.BUSINESS_SERVICE] += 3

    best_cat = max(scores, key=lambda c: scores[c])
    if scores[best_cat] == 0:
        return DomainCategory.WEB_SOFTWARE
    return best_cat


def resolve_category(requested_category: Optional[str], raw_text: str) -> DomainCategory:
    if requested_category and requested_category.lower() not in {"auto", ""}:
        for cat in DomainCategory:
            if cat.value == requested_category:
                return cat
    return detect_domain(raw_text)


def audit_against_rubric(
    category: DomainCategory,
    raw_text: str,
    confirmed_keys: Sequence[str],
    unclear_keys: Sequence[str],
    confirmed_quotes_map: Dict[str, str],
) -> List[RubricCheckResult]:
    """Deterministically checks extracted requirements against the selected domain rubric.

    Conditional/optional slots evaluate applicability before raising critical alarms.
    """
    text_lower = raw_text.lower()
    confirmed_set = {k for k in confirmed_keys if k}
    unclear_set = {k for k in unclear_keys if k}
    results: List[RubricCheckResult] = []

    for slot in DOMAIN_RUBRICS[category]:
        keyword_hits = [kw for kw in slot.keywords if re.search(r"\b" + re.escape(kw.strip()) + r"\b", text_lower)]
        matched_quote = confirmed_quotes_map.get(slot.key)

        if slot.key in confirmed_set and matched_quote:
            results.append(
                RubricCheckResult(
                    key=slot.key,
                    label=slot.label,
                    category=category,
                    importance=slot.importance,
                    applicable=True,
                    status="covered",
                    matched_evidence=matched_quote,
                    reason=f"Explicitly supported by client quote: \"{matched_quote}\".",
                )
            )
            continue

        if slot.key in unclear_set:
            results.append(
                RubricCheckResult(
                    key=slot.key,
                    label=slot.label,
                    category=category,
                    importance=slot.importance,
                    applicable=True,
                    status="unclear",
                    matched_evidence=keyword_hits[0] if keyword_hits else None,
                    reason="Mentioned ambiguously or inferred without verified verbatim support.",
                )
            )
            continue

        if keyword_hits:
            # Check if only vague timeline/design words were matched
            vague_only = all(h in {"clean", "modern", "next month", "asap", "soon"} for h in keyword_hits)
            results.append(
                RubricCheckResult(
                    key=slot.key,
                    label=slot.label,
                    category=category,
                    importance=slot.importance,
                    applicable=True,
                    status="unclear" if not vague_only else "missing",
                    matched_evidence=keyword_hits[0],
                    reason=f"Text references '{keyword_hits[0]}' but concrete rules/decisions are not yet locked.",
                )
            )
            continue

        # Determine applicability: core slots are generally applicable; optional slots on ultra-short briefs
        # are flagged as lower urgency rather than critical blockers.
        applicable = slot.importance in {"core", "conditional"}
        if not applicable:
            results.append(
                RubricCheckResult(
                    key=slot.key,
                    label=slot.label,
                    category=category,
                    importance=slot.importance,
                    applicable=False,
                    status="not_applicable",
                    matched_evidence=None,
                    reason="Optional check for this project type; revisit after core scope is locked.",
                )
            )
        else:
            results.append(
                RubricCheckResult(
                    key=slot.key,
                    label=slot.label,
                    category=category,
                    importance=slot.importance,
                    applicable=True,
                    status="missing",
                    matched_evidence=None,
                    reason=slot.why_it_matters,
                )
            )

    return results
