from __future__ import annotations

from typing import List

from app.schemas import DOMAIN_LABELS, DomainCategory, SampleRequestItem


SAMPLE_REQUESTS: List[SampleRequestItem] = [
    SampleRequestItem(
        id="clinic-booking",
        label="Clinic Booking App",
        category=DomainCategory.BOOKING_APPOINTMENTS,
        category_label=DOMAIN_LABELS[DomainCategory.BOOKING_APPOINTMENTS],
        project_name="Multi-Clinic Booking App",
        ambiguity_hint="High ambiguity (canonical Round 1 prompt)",
        raw_request="Build us a booking app for three clinics with WhatsApp alerts. Clean UI. Launch next month.",
    ),
    SampleRequestItem(
        id="ecommerce-store",
        label="Artisan E-Commerce",
        category=DomainCategory.ECOMMERCE_PAYMENTS,
        category_label=DOMAIN_LABELS[DomainCategory.ECOMMERCE_PAYMENTS],
        project_name="Kancheepuram Handloom Store",
        ambiguity_hint="Moderate ambiguity — payments & shipping open",
        raw_request=(
            "We need an e-commerce website to sell handmade silk sarees with product catalog, "
            "size and colour variants, shopping cart, and Razorpay checkout. Customers keep asking "
            "about WhatsApp order updates and GST invoices. Should look modern and launch in 6 weeks."
        ),
    ),
    SampleRequestItem(
        id="college-mgmt",
        label="College Management",
        category=DomainCategory.WEB_SOFTWARE,
        category_label=DOMAIN_LABELS[DomainCategory.WEB_SOFTWARE],
        project_name="CampusOps Portal",
        ambiguity_hint="Multi-role scope with missing RBAC & migration details",
        raw_request=(
            "Build a college management system for our engineering campus with student portal, "
            "attendance tracking, timetable, and exam results. Faculty need a separate dashboard. "
            "We currently keep records in Excel. Budget around Rs. 3,50,000 and need it ready ASAP."
        ),
    ),
    SampleRequestItem(
        id="food-delivery",
        label="Food Delivery App",
        category=DomainCategory.ECOMMERCE_PAYMENTS,
        category_label=DOMAIN_LABELS[DomainCategory.ECOMMERCE_PAYMENTS],
        project_name="QuickBite Hyperlocal",
        ambiguity_hint="Broad benchmark request ('like Swiggy')",
        raw_request=(
            "Need a food delivery app like Swiggy for our town with menu browsing, restaurant panel, "
            "driver app, live order tracking, and UPI payments. Android and iOS. Make it fast and scalable."
        ),
    ),
    SampleRequestItem(
        id="business-website",
        label="Business Website",
        category=DomainCategory.BUSINESS_SERVICE,
        category_label=DOMAIN_LABELS[DomainCategory.BUSINESS_SERVICE],
        project_name="Verdict Legal Advisory",
        ambiguity_hint="Missing copy, CMS, and hosting ownership",
        raw_request=(
            "Create a business website for our corporate law firm with a contact form and lead capture, "
            "plus a blog section so our team can publish articles. Clean UI, SEO friendly, launch next month."
        ),
    ),
    SampleRequestItem(
        id="mobile-fitness",
        label="Fitness Mobile App",
        category=DomainCategory.MOBILE_APPS,
        category_label=DOMAIN_LABELS[DomainCategory.MOBILE_APPS],
        project_name="PulseTrack Mobile",
        ambiguity_hint="Mobile permissions & offline sync stated, backend missing",
        raw_request=(
            "Build an iOS and Android fitness app using Flutter with offline mode, GPS location tracking "
            "for runs, push notifications for daily habit reminders, and Google Sign-In. "
            "Target launch 2027-02-15 with our existing Figma designs."
        ),
    ),
]


def get_sample_requests() -> List[SampleRequestItem]:
    return SAMPLE_REQUESTS
