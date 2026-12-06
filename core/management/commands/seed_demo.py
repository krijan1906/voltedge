"""Populate the store with a realistic demo catalog and activity.

Usage: python manage.py seed_demo
Safe to run more than once: records are matched by slug/SKU/email.
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from authentication.models import User
from cart.models import Cart, CartItem
from core.models import Announcement, Banner, ContactMessage
from orders.models import InventoryHistory, Order, OrderItem
from payments.models import Payment
from products.models import Brand, Category, Product, ProductImage, ProductSpecification, Review

CATEGORIES = [
    ("Smartphones", "smartphones", "smartphone", "Flagship phones, foldables and everyday 5G devices."),
    ("Laptops", "laptops", "laptop", "Ultrabooks, creator machines and high-refresh gaming laptops."),
    ("Desktop PCs", "desktops", "desktop", "Pre-built towers and compact workstations ready to run."),
    ("Computer Components", "components", "chip", "Motherboards, cases, power supplies and build essentials."),
    ("Graphics Cards", "graphics-cards", "gpu", "Ray-tracing GPUs for gaming, rendering and AI workloads."),
    ("Processors", "processors", "cpu", "High-core CPUs for productivity, gaming and content creation."),
    ("Memory & Storage", "memory-storage", "storage", "DDR5 kits, NVMe SSDs and high-speed storage."),
    ("Monitors", "monitors", "monitor", "4K, ultrawide and high-refresh displays for every desk."),
    ("Keyboards & Mice", "keyboards-mice", "keyboard", "Mechanical keyboards, precision mice and desk gear."),
    ("Audio", "audio", "headphones", "Noise-cancelling headphones, earbuds and studio gear."),
    ("Speakers", "speakers", "speaker", "Portable, smart and room-filling wireless speakers."),
    ("Smartwatches", "smartwatches", "watch", "Fitness tracking, LTE and premium smartwatch design."),
    ("Tablets", "tablets", "tablet", "Creative tablets and portable entertainment screens."),
    ("Gaming", "gaming", "gamepad", "Controllers, VR headsets and gaming accessories."),
    ("Printers", "printers", "printer", "Home office printers, scanners and ink-tank models."),
    ("Networking", "networking", "router", "Wi-Fi 6E mesh systems, gaming routers and switches."),
    ("Other Electronics", "other-electronics", "camera", "Cameras, drones, power banks, webcams and more."),
]

BRANDS = [
    ("Apple", "Design-led phones, laptops, tablets and wearables."),
    ("Samsung", "Displays, phones, storage and connected appliances."),
    ("Sony", "Audio, imaging, PlayStation and premium displays."),
    ("Dell", "Business laptops, monitors and workstation reliability."),
    ("ASUS", "Gaming hardware, motherboards and creator laptops."),
    ("Lenovo", "ThinkPad durability and versatile everyday tech."),
    ("NVIDIA", "Accelerated graphics and AI computing."),
    ("AMD", "High-performance CPUs and graphics."),
    ("Intel", "Processors and platform technology."),
    ("Logitech", "Precision peripherals for work and play."),
    ("HP", "Printers, desktops and dependable office tech."),
    ("TP-Link", "Mesh Wi-Fi and networking for every home."),
    ("Canon", "Cameras, lenses and home-office printing."),
    ("JBL", "Portable sound with serious output."),
    ("MSI", "Esports laptops, desktops and components."),
    ("Corsair", "Memory, cooling, power and gaming gear."),
    ("Google", "Helpful devices powered by Android and AI."),
    ("OnePlus", "Fast, fluid flagship experiences."),
    ("LG", "OLED displays and premium monitors."),
    ("Keychron", "Wireless mechanical keyboards."),
    ("Razer", "Competitive gaming peripherals."),
    ("Bose", "QuietComfort audio engineering."),
    ("Sonos", "Connected home audio."),
    ("Meta", "VR and mixed-reality hardware."),
    ("DJI", "Drones and aerial imaging."),
    ("Anker", "Charging and portable power."),
    ("Shure", "Studio-grade microphones."),
    ("NZXT", "Clean PC cases and cooling."),
]

CATEGORY_SPECS = {
    "smartphones": [("Display", "6.7-inch LTPO OLED, 120Hz"), ("Chipset", "Flagship octa-core"), ("Rear camera", "50MP triple camera"), ("Battery", "5,000mAh, fast charge"), ("Storage", "256GB")],
    "laptops": [("Processor", "12-core mobile CPU"), ("Graphics", "Dedicated GPU"), ("Memory", "16GB LPDDR5"), ("Storage", "1TB NVMe SSD"), ("Display", "14-inch high-resolution")],
    "desktops": [("Processor", "16-core desktop CPU"), ("Graphics", "Discrete ray-tracing GPU"), ("Memory", "32GB DDR5"), ("Storage", "1TB NVMe SSD + 2TB HDD"), ("OS", "Windows 11 Home")],
    "components": [("Form factor", "ATX"), ("Memory support", "DDR5, 4 DIMM slots"), ("Expansion", "PCIe 5.0 x16"), ("Warranty", "3 years")],
    "graphics-cards": [("Memory", "16GB GDDR6X"), ("Interface", "PCIe 4.0 x16"), ("Outputs", "3× DisplayPort, 1× HDMI 2.1"), ("Power", "850W PSU recommended")],
    "processors": [("Cores / threads", "16 / 32"), ("Boost clock", "Up to 5.8GHz"), ("Socket", "LGA 1700"), ("TDP", "125W")],
    "memory-storage": [("Capacity", "2TB"), ("Interface", "PCIe 4.0 NVMe"), ("Read speed", "Up to 7,450MB/s"), ("Warranty", "5 years")],
    "monitors": [("Panel", "IPS / OLED"), ("Resolution", "3840 × 2160"), ("Refresh rate", "144Hz"), ("Ports", "HDMI 2.1, DisplayPort, USB-C")],
    "keyboards-mice": [("Connectivity", "Bluetooth + 2.4GHz"), ("Battery", "Up to 70 hours"), ("Compatibility", "Windows, macOS, Linux")],
    "audio": [("Driver", "40mm dynamic"), ("Noise cancelling", "Adaptive hybrid ANC"), ("Battery", "Up to 30 hours"), ("Connectivity", "Bluetooth 5.3, USB-C")],
    "speakers": [("Output", "30W RMS"), ("Battery", "Up to 12 hours"), ("Water resistance", "IP67"), ("Connectivity", "Bluetooth 5.3")],
    "smartwatches": [("Display", "AMOLED always-on"), ("Battery", "Up to 36 hours"), ("Water resistance", "10 ATM"), ("Sensors", "GPS, ECG, SpO2")],
    "tablets": [("Display", "12.9-inch Liquid Retina"), ("Chipset", "Flagship octa-core"), ("Storage", "256GB"), ("Battery", "All-day battery")],
    "gaming": [("Connectivity", "Bluetooth / USB-C"), ("Battery", "Up to 12 hours"), ("Compatibility", "PC, console, mobile")],
    "printers": [("Functions", "Print, scan, copy, fax"), ("Print speed", "22 ppm"), ("Connectivity", "Wi-Fi, USB, Ethernet"), ("Duplex", "Automatic")],
    "networking": [("Standard", "Wi-Fi 6E tri-band"), ("Speed", "Up to 5,400Mbps"), ("Ports", "2.5GbE WAN + 3× LAN"), ("Coverage", "Up to 5,500 sq ft")],
    "other-electronics": [("Connectivity", "Bluetooth / Wi-Fi"), ("Battery", "Rechargeable lithium-ion"), ("Warranty", "1 year")],
}

PRODUCTS = [
    # name, sku, category, brand, price, discount, stock, featured, color, blurb
    ("iPhone 15 Pro Max 256GB", "APL-IP15PM-256", "smartphones", "Apple", 1199, 1099, 18, True, "Natural Titanium", "Aerospace-grade titanium, the A17 Pro chip and a versatile 5× telephoto camera make this Apple's most capable phone."),
    ("Samsung Galaxy S24 Ultra 512GB", "SAM-S24U-512", "smartphones", "Samsung", 1299, 1149, 12, True, "Titanium Gray", "A 200MP camera system, built-in S Pen and Galaxy AI tools in a bright 6.8-inch flat display."),
    ("Google Pixel 8 Pro 256GB", "GOO-PX8P-256", "smartphones", "Google", 999, 899, 22, False, "Obsidian", "Tensor G3, seven years of updates and the most helpful Pixel camera experience yet."),
    ("OnePlus 12 256GB", "ONE-OP12-256", "smartphones", "OnePlus", 799, None, 30, False, "Flowy Emerald", "Snapdragon 8 Gen 3, 100W charging and a smooth 120Hz ProXDR display."),

    ("MacBook Pro 14-inch M3 Pro", "APL-MBP14-M3P", "laptops", "Apple", 1999, 1849, 9, True, "Space Black", "M3 Pro performance, a stunning Liquid Retina XDR display and up to 18 hours of battery life."),
    ("Dell XPS 15 OLED", "DEL-XPS15-OLED", "laptops", "Dell", 1899, 1699, 7, False, "Platinum", "A premium 15-inch creator laptop with an OLED touch display and RTX graphics."),
    ("ASUS ROG Zephyrus G16", "ASU-ROG-G16", "laptops", "ASUS", 1799, 1599, 6, True, "Eclipse Gray", "A slim 16-inch gaming machine with a 240Hz OLED panel and RTX 4070 graphics."),
    ("Lenovo ThinkPad X1 Carbon Gen 12", "LEN-X1C-G12", "laptops", "Lenovo", 1649, None, 11, False, "Deep Black", "The business-class ThinkPad: lightweight carbon fibre, a superb keyboard and all-day endurance."),

    ("MSI Infinite RS Gaming Desktop", "MSI-INF-RS", "desktops", "MSI", 2499, 2299, 5, True, "Black", "A ready-to-game tower with an unlocked Intel CPU, RTX 4080 and liquid cooling."),
    ("HP Pavilion Desktop TP01", "HP-PAV-TP01", "desktops", "HP", 899, 799, 14, False, "Silver", "A compact everyday desktop for home office, study and light creative work."),

    ("NVIDIA GeForce RTX 4080 Super 16GB", "NVD-RTX4080S", "graphics-cards", "NVIDIA", 1199, 1099, 8, True, "Black", "Fourth-generation Tensor cores and DLSS 3.5 deliver flagship 4K gaming performance."),
    ("AMD Radeon RX 7900 XTX 24GB", "AMD-RX7900XTX", "graphics-cards", "AMD", 999, 899, 10, False, "Black", "24GB of GDDR6 and RDNA 3 architecture for high-frame-rate 4K gaming."),
    ("Intel Core i9-14900K", "INT-I9-14900K", "processors", "Intel", 589, 549, 15, True, "Silver", "24 cores, 32 threads and up to 6.0GHz for uncompromising gaming and creation."),
    ("AMD Ryzen 9 7950X", "AMD-R9-7950X", "processors", "AMD", 549, 499, 13, False, "Silver", "16 Zen 4 cores built for heavy multitasking, rendering and compilation."),
    ("Corsair Vengeance 32GB DDR5-6000", "COR-VEN-32G-6000", "memory-storage", "Corsair", 139, 119, 40, False, "Black", "A 2×16GB DDR5 kit tuned for AMD EXPO and Intel XMP 3.0 platforms."),
    ("Samsung 990 Pro 2TB NVMe SSD", "SAM-990P-2TB", "memory-storage", "Samsung", 189, 159, 25, True, "Black", "Sequential reads up to 7,450MB/s with outstanding endurance for work and play."),
    ("ASUS ROG Strix X670E-E Gaming", "ASU-X670E-E", "components", "ASUS", 429, 399, 12, False, "Black", "A feature-packed AM5 motherboard with PCIe 5.0, Wi-Fi 6E and robust VRMs."),
    ("Corsair RM850x 850W Gold PSU", "COR-RM850X", "components", "Corsair", 149, 129, 20, False, "Black", "Fully modular 80 PLUS Gold power with quiet zero-RPM operation at low loads."),
    ("NZXT H7 Flow Mid-Tower Case", "NZX-H7-FLOW", "components", "NZXT", 129, None, 18, False, "White", "High-airflow mesh panels and clean cable management for modern builds."),
    ("Corsair K70 RGB Pro Keyboard", "COR-K70-PRO", "keyboards-mice", "Corsair", 169, 149, 21, False, "Black", "A tournament-ready mechanical keyboard with per-key RGB and a durable aluminium frame."),

    ("LG UltraGear 27GR95QE OLED", "LG-27GR95QE", "monitors", "LG", 499, 429, 16, True, "Black", "A 27-inch QHD OLED gaming monitor with a blistering 240Hz refresh rate."),
    ("Dell UltraSharp U3223QE 4K", "DEL-U3223QE", "monitors", "Dell", 899, 799, 9, False, "Silver", "A 32-inch 4K IPS Black display with USB-C hub and exceptional colour accuracy."),
    ("Logitech MX Master 3S", "LOG-MX3S", "keyboards-mice", "Logitech", 99, 89, 50, True, "Graphite", "An 8K DPI quiet-click mouse with MagSpeed scrolling and multi-device flow."),
    ("Keychron Q1 Pro Wireless", "KEY-Q1-PRO", "keyboards-mice", "Keychron", 199, 179, 24, False, "Black", "A gasket-mounted 75% mechanical keyboard with QMK/VIA and Bluetooth."),
    ("Razer BlackWidow V4 Pro", "RAZ-BW-V4P", "keyboards-mice", "Razer", 229, 199, 18, False, "Black", "Full-size mechanical gaming keyboard with command dial and wrist rest."),

    ("Sony WH-1000XM5 Headphones", "SON-WH1000XM5", "audio", "Sony", 399, 349, 28, True, "Black", "Industry-leading noise cancellation, exceptional call quality and 30-hour battery life."),
    ("Apple AirPods Pro 2 USB-C", "APL-APP2-USBC", "audio", "Apple", 249, 229, 35, False, "White", "Adaptive audio, USB-C charging and a big leap in noise cancellation."),
    ("Bose QuietComfort Ultra", "BOS-QCU", "audio", "Bose", 429, None, 15, False, "Black", "Immersive spatial audio with Bose's most refined noise cancellation."),
    ("Shure MV7 USB Podcast Mic", "SHU-MV7", "audio", "Shure", 249, 219, 19, False, "Black", "A broadcast-quality dynamic microphone with USB and XLR outputs."),
    ("JBL Flip 6 Portable Speaker", "JBL-FLIP6", "speakers", "JBL", 129, 109, 32, False, "Blue", "Bold JBL Pro Sound, IP67 protection and 12 hours of playtime."),
    ("Sonos Era 300 Smart Speaker", "SON-ERA300", "speakers", "Sonos", 449, 399, 10, False, "Black", "Six drivers deliver spatial audio with Dolby Atmos in a compact smart speaker."),
    ("Samsung Galaxy Watch 6 Classic", "SAM-GW6C-47", "smartwatches", "Samsung", 399, 349, 20, False, "Black", "A rotating bezel, advanced sleep coaching and comprehensive health tracking."),
    ("Apple Watch Ultra 2", "APL-AWU2", "smartwatches", "Apple", 799, 749, 14, True, "Titanium", "A rugged titanium adventure watch with a 3000-nit display and multi-day battery."),

    ("Apple iPad Pro 12.9-inch M2", "APL-IPP129-M2", "tablets", "Apple", 1099, 999, 12, True, "Space Gray", "The M2 iPad Pro with Liquid Retina XDR and Apple Pencil hover."),
    ("Samsung Galaxy Tab S9 Ultra", "SAM-TABS9U", "tablets", "Samsung", 999, 899, 8, False, "Graphite", "A 14.6-inch AMOLED canvas with included S Pen and DeX productivity."),

    ("Sony DualSense Wireless Controller", "SON-DUALSENSE", "gaming", "Sony", 69, 59, 60, False, "White", "Haptic feedback, adaptive triggers and a built-in microphone for PS5."),
    ("Meta Quest 3 128GB", "MET-Q3-128", "gaming", "Meta", 499, 449, 13, True, "White", "Mixed reality gaming with pancake optics and the powerful Snapdragon XR2 Gen 2."),

    ("HP OfficeJet Pro 9015e", "HP-OJ9015E", "printers", "HP", 229, 199, 17, False, "White", "A fast all-in-one printer with automatic duplex and HP+ smart features."),
    ("Canon PIXMA G7020 MegaTank", "CAN-G7020", "printers", "Canon", 299, None, 12, False, "Black", "High-volume refillable ink-tank printing with Wi-Fi and auto duplex."),

    ("TP-Link Deco XE75 Pro Mesh", "TPL-XE75P", "networking", "TP-Link", 299, 269, 22, False, "White", "Tri-band Wi-Fi 6E mesh covering up to 5,500 sq ft with 2.5GbE."),
    ("ASUS ROG Rapture GT-AX11000", "ASU-GTAX11000", "networking", "ASUS", 399, 349, 9, False, "Black", "A tri-band gaming router with 10Gbps ports and aggressive game acceleration."),

    ("Canon EOS R6 Mark II Body", "CAN-R6M2", "other-electronics", "Canon", 2499, 2299, 6, True, "Black", "A 24.2MP full-frame hybrid camera with 40fps bursts and 6K oversampled video."),
    ("DJI Mini 4 Pro Drone", "DJI-MINI4P", "other-electronics", "DJI", 759, 699, 11, False, "Gray", "A sub-250g drone with omnidirectional sensing and 4K/60fps HDR video."),
    ("Anker 737 Power Bank 24,000mAh", "ANK-737", "other-electronics", "Anker", 149, 129, 45, False, "Black", "A 140W three-port power bank that can fast-charge laptops and phones."),
    ("Logitech Brio 4K Webcam", "LOG-BRIO-4K", "other-electronics", "Logitech", 199, 179, 27, False, "Black", "4K UHD streaming with HDR, auto light correction and Windows Hello."),
    ("Samsung 65-inch S90C OLED TV", "SAM-S90C-65", "other-electronics", "Samsung", 1799, 1599, 7, False, "Black", "Quantum Dot OLED with vibrant colour, 144Hz gaming and smart TV apps."),
]

PRODUCT_IMAGES = {
    "APL-IP15PM-256": ["smartphone-main", "smartphone-side", "smartphone-alt2"],
    "SAM-S24U-512": ["smartphone-alt", "smartphone-side", "smartphone-main"],
    "GOO-PX8P-256": ["smartphone-alt2", "smartphone-main", "smartphone-side"],
    "ONE-OP12-256": ["smartphone-side", "smartphone-alt2", "smartphone-main"],
    "APL-MBP14-M3P": ["laptop-main", "laptop-side", "laptop-alt"],
    "DEL-XPS15-OLED": ["laptop-alt", "laptop-side", "laptop-main"],
    "ASU-ROG-G16": ["laptop-side", "laptop-main", "laptop-alt"],
    "LEN-X1C-G12": ["laptop-main", "laptop-alt", "laptop-side"],
    "MSI-INF-RS": ["desktop", "case", "motherboard"],
    "HP-PAV-TP01": ["desktop", "motherboard", "case"],
    "NVD-RTX4080S": ["gpu", "motherboard", "case"],
    "AMD-RX7900XTX": ["gpu", "case", "motherboard"],
    "INT-I9-14900K": ["cpu", "motherboard"],
    "AMD-R9-7950X": ["cpu", "motherboard"],
    "COR-VEN-32G-6000": ["ram", "motherboard", "ssd"],
    "SAM-990P-2TB": ["ssd", "ram", "motherboard"],
    "ASU-X670E-E": ["motherboard", "cpu", "case"],
    "COR-RM850X": ["psu", "case", "motherboard"],
    "NZX-H7-FLOW": ["case", "motherboard", "psu"],
    "COR-K70-PRO": ["gaming-keyboard", "keyboard-side", "keyboard-main"],
    "LG-27GR95QE": ["monitor-main", "monitor-side"],
    "DEL-U3223QE": ["monitor-side", "monitor-main"],
    "LOG-MX3S": ["mouse", "keyboard-main", "gaming-keyboard"],
    "KEY-Q1-PRO": ["keyboard-main", "keyboard-side", "gaming-keyboard"],
    "RAZ-BW-V4P": ["keyboard-side", "gaming-keyboard", "keyboard-main"],
    "SON-WH1000XM5": ["headphones-main", "headphones-side", "headphones-alt"],
    "APL-APP2-USBC": ["earbuds", "headphones-alt", "headphones-main"],
    "BOS-QCU": ["headphones-alt", "headphones-side", "headphones-main"],
    "SHU-MV7": ["microphone", "headphones-main", "headphones-alt"],
    "JBL-FLIP6": ["speaker-main", "speaker-alt", "speaker-side"],
    "SON-ERA300": ["speaker-side", "speaker-main", "speaker-alt"],
    "SAM-GW6C-47": ["smartwatch-side", "smartwatch-main"],
    "APL-AWU2": ["smartwatch-main", "smartwatch-side"],
    "APL-IPP129-M2": ["tablet-main", "tablet-side", "tablet-alt"],
    "SAM-TABS9U": ["tablet-side", "tablet-alt", "tablet-main"],
    "SON-DUALSENSE": ["controller", "gaming-setup"],
    "MET-Q3-128": ["vr", "controller", "gaming-setup"],
    "HP-OJ9015E": ["printer"],
    "CAN-G7020": ["printer"],
    "TPL-XE75P": ["router"],
    "ASU-GTAX11000": ["router"],
    "CAN-R6M2": ["camera"],
    "DJI-MINI4P": ["drone"],
    "ANK-737": ["powerbank"],
    "LOG-BRIO-4K": ["webcam"],
    "SAM-S90C-65": ["tv"],
}


class Command(BaseCommand):
    help = "Seed categories, brands, products, demo users, orders, reviews and content."

    def add_arguments(self, parser):
        parser.add_argument("--skip-orders", action="store_true", help="Do not create demo orders")

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)
        self.stdout.write("Seeding VoltEdge demo data…")

        categories = {}
        for order_index, (name, slug, icon, description) in enumerate(CATEGORIES):
            category, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name, "icon": icon, "description": description,
                    "is_active": True, "display_order": order_index,
                    "image": f"categories/{slug}.jpg",
                },
            )
            categories[slug] = category

        brands = {}
        for name, description in BRANDS:
            brand, _ = Brand.objects.update_or_create(
                name=name, defaults={"description": description, "is_active": True}
            )
            brands[name] = brand

        created_products = []
        for index, row in enumerate(PRODUCTS):
            name, sku, cat_slug, brand_name, price, discount, stock, featured, color, blurb = row
            image_list = PRODUCT_IMAGES[sku]
            main_image = image_list[0]
            product, created = Product.objects.update_or_create(
                sku=sku,
                defaults={
                    "name": name,
                    "category": categories[cat_slug],
                    "brand": brands[brand_name],
                    "short_description": blurb[:290],
                    "description": (
                        f"{blurb}\n\n"
                        f"The {name} is a hand-picked addition to the VoltEdge catalog. Every unit is "
                        "sourced through authorised distribution, inspected before dispatch and covered "
                        "by the manufacturer warranty. Pair it with our setup services for a complete build."
                    ),
                    "price": Decimal(str(price)),
                    "discount_price": Decimal(str(discount)) if discount else None,
                    "stock": stock,
                    "low_stock_threshold": 5,
                    "image": f"products/{main_image}.jpg",
                    "warranty": "24 months manufacturer warranty",
                    "color": color,
                    "is_active": True,
                    "is_featured": featured,
                },
            )
            product.images.all().delete()
            for gallery_index, image_name in enumerate(image_list[:3]):
                ProductImage.objects.create(
                    product=product,
                    image=f"products/{image_name}.jpg",
                    alt_text=f"{name} — view {gallery_index + 1}",
                    is_primary=(gallery_index == 0),
                    display_order=gallery_index,
                )
            specs = CATEGORY_SPECS[cat_slug] + [
                ("Brand", brand_name),
                ("Model", sku),
                ("In the box", "Device, documentation, original accessories"),
            ]
            if product.specifications.count() == 0:
                ProductSpecification.objects.bulk_create([
                    ProductSpecification(product=product, name=spec_name, value=spec_value, display_order=i)
                    for i, (spec_name, spec_value) in enumerate(specs)
                ])
            created_products.append(product)

        # Users -----------------------------------------------------------------
        admin, created = User.objects.get_or_create(
            email="admin@voltedge.com",
            defaults={
                "first_name": "Krijan", "last_name": "Maharjan", "is_staff": True,
                "is_superuser": True, "is_active": True, "is_email_verified": True,
            },
        )
        if created:
            admin.set_password("Admin@12345")
            admin.save()
        manager, created = User.objects.get_or_create(
            email="manager@voltedge.com",
            defaults={
                "first_name": "Maya", "last_name": "Shrestha", "is_staff": True,
                "is_active": True, "is_email_verified": True,
            },
        )
        if created:
            manager.set_password("Manager@12345")
            manager.save()

        demo_customers = []
        customer_specs = [
            ("demo@voltedge.com", "Aarav", "Sharma", "Customer@12345", "+977 9801234567", "Kathmandu"),
            ("sarah@example.com", "Sarah", "Bennett", "Customer@12345", "+1 415 555 0132", "San Francisco"),
            ("nisha@example.com", "Nisha", "Rai", "Customer@12345", "+977 9812345678", "Pokhara"),
        ]
        for email, first, last, password, phone, city in customer_specs:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": first, "last_name": last, "is_active": True,
                    "is_email_verified": True,
                },
            )
            if created:
                user.set_password(password)
                user.save()
            profile = user.profile
            profile.phone = phone
            profile.city = city
            profile.save()
            demo_customers.append(user)

        # Wishlist/cart samples ------------------------------------------------
        cart, _ = Cart.objects.get_or_create(user=demo_customers[0])
        if not cart.items.exists():
            CartItem.objects.create(cart=cart, product=created_products[24], quantity=1)
            CartItem.objects.create(cart=cart, product=created_products[1], quantity=1)
        from cart.models import Wishlist, WishlistItem
        wishlist, _ = Wishlist.objects.get_or_create(user=demo_customers[0])
        for product in created_products[:3]:
            WishlistItem.objects.get_or_create(wishlist=wishlist, product=product)

        # Reviews --------------------------------------------------------------
        review_texts = [
            (5, "Exactly what I needed", "Fast delivery, sealed packaging and the product is flawless. The build quality is every bit as good as the reviews say."),
            (4, "Great value", "Performance is excellent for the price. Shipping took two days and support answered my setup question quickly."),
            (5, "Premium experience", "The finish, the box, the accessories — everything feels considered. Would absolutely buy from VoltEdge again."),
            (5, "Worth the upgrade", "Replaced a four-year-old device and the difference is night and day. Battery life is outstanding."),
            (4, "Solid buy", "Does everything advertised. Docked one star only because I wish a case was included."),
            (5, "Superb display", "Colours are accurate and the high refresh rate makes everything feel immediate. Very happy."),
            (4, "Quiet and powerful", "Runs cool under load and the fans stay quiet. Setup was plug-and-play."),
            (5, "My daily driver", "I use it every day for work and it hasn't skipped a beat. Highly recommended."),
        ]
        for i, product in enumerate(created_products[::4]):
            reviewer = demo_customers[i % len(demo_customers)]
            rating, title, comment = review_texts[i % len(review_texts)]
            Review.objects.get_or_create(
                product=product, user=reviewer,
                defaults={"rating": rating, "title": title, "comment": comment, "is_approved": True},
            )
        if created_products:
            Review.objects.get_or_create(
                product=created_products[-1], user=demo_customers[2],
                defaults={"rating": 4, "title": "Awaiting moderation", "comment": "Looks great so far — submitting for review.", "is_approved": False},
            )

        # Banners / announcements ---------------------------------------------
        Banner.objects.update_or_create(
            title="Gear that keeps up with you",
            defaults={
                "eyebrow": "New season. New power.",
                "subtitle": "Flagship laptops, GPUs and audio — curated, warranty-backed and ready to ship.",
                "image": "banners/hero-main.jpg", "cta_text": "Shop the collection",
                "cta_url": "/products/", "placement": "hero", "is_active": True,
                "display_order": 0, "accent": "#2563eb",
            },
        )
        Banner.objects.update_or_create(
            title="Build your dream rig",
            defaults={
                "eyebrow": "Components event",
                "subtitle": "Save up to 20% on selected graphics cards, processors and DDR5 memory.",
                "image": "banners/hero-gaming.jpg", "cta_text": "Explore components",
                "cta_url": "/products/?category=graphics-cards", "placement": "hero", "is_active": True,
                "display_order": 1, "accent": "#06b6d4",
            },
        )
        Banner.objects.update_or_create(
            title="Workstation week",
            defaults={
                "subtitle": "Up to $300 off creator desktops and 4K monitors.", "image": "banners/promo-desktop.jpg",
                "cta_text": "Shop workstations", "cta_url": "/products/?category=desktops",
                "placement": "promo", "is_active": True, "display_order": 0, "accent": "#8b5cf6",
            },
        )
        Banner.objects.update_or_create(
            title="Sound, upgraded",
            defaults={
                "subtitle": "Noise-cancelling headphones and speakers from $109.", "image": "banners/promo-audio.jpg",
                "cta_text": "Shop audio", "cta_url": "/products/?category=audio",
                "placement": "promo", "is_active": True, "display_order": 1, "accent": "#f59e0b",
            },
        )
        Announcement.objects.update_or_create(
            message="Free express shipping on orders over $499 · 14-day hassle-free returns",
            defaults={"is_active": True},
        )
        Announcement.objects.update_or_create(
            message="New: RTX 4080 Super and Ryzen 9 builds are now in stock.",
            defaults={"is_active": True},
        )
        ContactMessage.objects.get_or_create(
            email="maya.c@example.com", subject="Bulk order for our studio",
            defaults={
                "name": "Maya Cooper", "phone": "+1 202 555 0188",
                "message": "Hi, we're outfitting a 12-seat editing studio and would like a quote for monitors and docking stations.",
            },
        )

        # Demo orders ----------------------------------------------------------
        if not options["skip_orders"] and not Order.objects.exists():
            self._create_orders(demo_customers, created_products)

        self.stdout.write(self.style.SUCCESS(
            f"Seed complete: {len(created_products)} products, {len(CATEGORIES)} categories, "
            f"{len(BRANDS)} brands. Admin: admin@voltedge.com / Admin@12345. "
            "Customer: demo@voltedge.com / Customer@12345"
        ))

    def _create_orders(self, customers, products):
        now = timezone.now()
        order_specs = [
            (customers[0], [products[24], products[22]], Order.STATUS_DELIVERED, Order.PAYMENT_PAID, 6),
            (customers[1], [products[0], products[26]], Order.STATUS_SHIPPED, Order.PAYMENT_PAID, 3),
            (customers[0], [products[4]], Order.STATUS_PROCESSING, Order.PAYMENT_PENDING, 2),
            (customers[2], [products[19], products[27]], Order.STATUS_PENDING, Order.PAYMENT_PENDING, 1),
            (customers[1], [products[10]], Order.STATUS_DELIVERED, Order.PAYMENT_PAID, 5),
            (customers[0], [products[14], products[15]], Order.STATUS_CANCELLED, Order.PAYMENT_CANCELLED, 4),
        ]
        for user, items, status, payment_status, days_ago in order_specs:
            subtotal = sum((p.effective_price for p in items), Decimal("0"))
            shipping = Decimal("0") if subtotal >= Decimal("499") else Decimal("9.99")
            total = subtotal + shipping
            order = Order.objects.create(
                user=user, email=user.email, full_name=user.full_name,
                phone=user.profile.phone or "+977 9800000000",
                address_line1="123 Tech Avenue", city=user.profile.city or "Kathmandu",
                state="Bagmati", postal_code="44600", country="Nepal",
                subtotal=subtotal, discount_total=Decimal("0"), shipping_fee=shipping, total=total,
                status=status, payment_method="cod", payment_status=payment_status,
            )
            for product in items:
                OrderItem.objects.create(
                    order=order, product=product, product_name=product.name, sku=product.sku,
                    image=product.image.name if product.image else "",
                    unit_price=product.effective_price, original_price=product.price,
                    quantity=1, line_total=product.effective_price,
                )
                product.sold_count += 1
                product.save(update_fields=["sold_count"])
            Payment.objects.create(
                order=order, method="cod", amount=total, status=payment_status,
                paid_at=now if payment_status == Order.PAYMENT_PAID else None,
            )
            if status == Order.STATUS_SHIPPED:
                order.tracking_number = "VE-TRACK-4402"
                order.save(update_fields=["tracking_number"])
            Order.objects.filter(pk=order.pk).update(created_at=now - timedelta(days=days_ago))
