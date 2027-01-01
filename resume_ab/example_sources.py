"""Public résumés behind the example friends chart.

Each example is one fixture. Elo comes from placing that résumé. Prestige
comes from scoring the company named on the card, which appears on the résumé.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExampleSource:
    id: str
    corpus: str
    file: str
    company: str | None
    school: str | None
    level: str
    discipline: str


EXAMPLE_SOURCES: tuple[ExampleSource, ...] = (
    ExampleSource(
        "example-01", "cs", "160.txt", "SpaceX", "Michigan", "Student", "software"
    ),
    ExampleSource(
        "example-02", "cs", "060.txt", "Google", "Cornell", "Student", "software"
    ),
    ExampleSource(
        "example-03", "cs", "115.txt", "Meta", "Cambridge", "Student", "software"
    ),
    ExampleSource(
        "example-04", "cs", "149.txt", "Apple", "South Florida", "Student", "software"
    ),
    ExampleSource(
        "example-05", "cs", "040.txt", "Uber", "BITS Pilani", "New grad", "electrical"
    ),
    ExampleSource(
        "example-07", "cs", "090.txt", "Palantir", "Michigan", "New grad", "electrical"
    ),
    ExampleSource(
        "example-08", "cs", "089.txt", "Stripe", "Washington", "New grad", "computer"
    ),
    ExampleSource(
        "example-09", "cs", "077.txt", "LinkedIn", "Waterloo", "Student", "software"
    ),
    ExampleSource(
        "example-10", "cs", "069.txt", "NASA", "San Jose State", "Student", "computer"
    ),
    ExampleSource(
        "example-11", "cs", "123.txt", "AMD", "UC Santa Barbara", "Student", "computer"
    ),
    ExampleSource(
        "example-12", "cs", "093.txt", "Intel", "Berkeley", "Student", "electrical"
    ),
    ExampleSource(
        "example-13",
        "cs",
        "114.txt",
        "Goldman Sachs",
        "Edinburgh",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-14", "cs", "164.txt", "Capital One", "Berkeley", "Student", "software"
    ),
    ExampleSource(
        "example-15", "cs", "080.txt", "Shopify", "Waterloo", "Student", "software"
    ),
    ExampleSource(
        "example-17", "cs", "078.txt", "PlayStation", "Waterloo", "Student", "software"
    ),
    ExampleSource(
        "example-18",
        "cs",
        "020.txt",
        "Texas Instruments India",
        None,
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-19", "cs", "061.txt", "TD Bank", "NJIT", "Student", "software"
    ),
    ExampleSource(
        "example-20",
        "cs",
        "074.txt",
        "Honeywell Technologies",
        "Stony Brook",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-21", "cs", "083.txt", "Grammarly", "Waterloo", "Student", "software"
    ),
    ExampleSource(
        "example-22", "cs", "084.txt", "Tenstorrent", "Waterloo", "Student", "software"
    ),
    ExampleSource("example-23", "cs", "042.txt", "IBM", "UPES", "Student", "software"),
    ExampleSource(
        "example-24",
        "cs",
        "066.txt",
        "Blackhawk Network",
        "Maryland",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-25", "cs", "091.txt", "Cargill", "Chapman", "New grad", "software"
    ),
    ExampleSource(
        "example-26",
        "cs",
        "147.txt",
        "UniteCare Software Solutions",
        "IIT Madras",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-27",
        "cs",
        "132.txt",
        "Expedia Group",
        "Virginia",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-28", "cs", "129.txt", "Fenergo", "Dundalk", "Student", "software"
    ),
    ExampleSource(
        "example-29",
        "cs",
        "071.txt",
        "Dassault Systèmes",
        "UC Irvine",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-30", "cs", "063.txt", "GoDaddy", "Florida", "Student", "software"
    ),
    ExampleSource(
        "example-31", "cs", "068.txt", "Verkada", "Georgia Tech", "Student", "software"
    ),
    ExampleSource(
        "example-32",
        "cs",
        "059.txt",
        "Tata Technologies Limited",
        "SMIT",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-33", "cs", "087.txt", "Infosys", "Amity", "Student", "software"
    ),
    ExampleSource(
        "example-34", "cs", "031.txt", "Cognizant", "SGSITS", "New grad", "electrical"
    ),
    ExampleSource(
        "example-35",
        "cs",
        "116.txt",
        "Pinnacle Labs Pvt. Ltd",
        "VIT",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-36", "cs", "095.txt", "Sooru.AI", "VIT", "New grad", "software"
    ),
    ExampleSource(
        "example-37", "cs", "103.txt", "PayGlocal", "Chitkara", "Student", "software"
    ),
    ExampleSource(
        "example-38", "cs", "122.txt", "Astrik", "FAST-NUCES", "Student", "software"
    ),
    ExampleSource(
        "example-39",
        "cs",
        "137.txt",
        "Flops and Friends",
        "Northeastern",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-40",
        "cs",
        "150.txt",
        "VALT Health",
        "Northeastern",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-41",
        "cs",
        "143.txt",
        "Trailspur Capital Partners",
        "TCU",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-42", "cs", "152.txt", "Semgrep", "Colby", "Student", "software"
    ),
    ExampleSource(
        "example-43",
        "cs",
        "003.txt",
        "Mobile Klinik",
        "Waterloo",
        "Student",
        "computer",
    ),
    ExampleSource(
        "example-44",
        "cs",
        "163.txt",
        "Zaalima Development",
        "IIIT",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-45",
        "cs",
        "016.txt",
        "Food For Good",
        "Toronto Metropolitan",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-46", "cs", "037.txt", None, "Cornell", "Student", "software"
    ),
    ExampleSource(
        "example-47", "cs", "006.txt", "McDonald's", "McGill", "Student", "software"
    ),
    ExampleSource(
        "example-48",
        "cs",
        "130.txt",
        "TechtoGreen Drone & Robotics Private Limited",
        "VIT-AP",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-49",
        "cs",
        "038.txt",
        "City of Stockton",
        "Pacific",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-50", "cs", "098.txt", "WEDOGOOD", "RCOEM", "Student", "software"
    ),
    ExampleSource(
        "example-51",
        "cs",
        "145.txt",
        "Vet Scientia",
        "Sierra College",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-52",
        "cs",
        "167.txt",
        "Assigninc Solution Pvt. Ltd",
        "Poornima",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-53", "cs", "159.txt", "Webamboos", "Timișoara", "Student", "software"
    ),
    ExampleSource(
        "example-54",
        "cs",
        "015.txt",
        "Suyog Electricals Ltd",
        "MS University",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-55", "cs", "134.txt", "Appergence OPC", "Makati", "Student", "software"
    ),
    ExampleSource(
        "example-56",
        "cs",
        "088.txt",
        "FlyRank AI",
        "Rajarambapu",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-57",
        "cs",
        "155.txt",
        "The Whiskey Library",
        "GTBIT",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-58",
        "cs",
        "169.txt",
        "Ames National Laboratory",
        "Iowa State",
        "Student",
        "computer",
    ),
    ExampleSource(
        "example-59",
        "cs",
        "170.txt",
        "Northeast Metropolitan Regional Vocational School",
        "UMass Lowell",
        "New grad",
        "software",
    ),
    ExampleSource(
        "example-60",
        "cs",
        "171.txt",
        "Engie Energy Access",
        "Pacific Lutheran",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-61",
        "cs",
        "172.txt",
        "LokaLingo Tech AI Startup",
        "San Diego Community College",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-62",
        "cs",
        "173.txt",
        "U.S. Department of Homeland Security",
        "Mercy",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-63",
        "cs",
        "174.txt",
        "iMerit Technology",
        "LSU New Orleans",
        "New grad",
        "software",
    ),
    ExampleSource("example-64", "cs", "175.txt", "YMCA", "UNC", "Student", "software"),
    ExampleSource(
        "example-65",
        "cs",
        "176.txt",
        "WorkSource Spokane",
        "Eastern Washington",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-66",
        "cs",
        "177.txt",
        "Morgan State University Applied AI Lab",
        "Morgan State",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-67",
        "cs",
        "178.txt",
        "Amazon",
        "Western Governors",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-68", "cs", "179.txt", "Adobe", "Alabama A&M", "Student", "software"
    ),
    ExampleSource(
        "example-69",
        "cs",
        "180.txt",
        "Mary Mercedes Swim",
        "Michigan",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-70",
        "cs",
        "181.txt",
        "Family Dollar",
        "UMass Boston",
        "Student",
        "software",
    ),
    ExampleSource(
        "example-71",
        "noncs",
        "001.txt",
        "Intuitive Machines",
        "UT Austin",
        "Student",
        "mechanical",
    ),
    ExampleSource(
        "example-72",
        "noncs",
        "006.txt",
        "Blue Origin",
        "Georgia Tech",
        "Student",
        "aerospace",
    ),
    ExampleSource(
        "example-73",
        "noncs",
        "036.txt",
        "Cambridge Health Alliance",
        "UMass Boston",
        "Student",
        "finance",
    ),
    ExampleSource(
        "example-74",
        "noncs",
        "042.txt",
        "Exalta Group",
        "Kelley",
        "Student",
        "consulting",
    ),
    ExampleSource(
        "example-75", "noncs", "043.txt", "Deloitte", "Maryland", "Student", "software"
    ),
    ExampleSource(
        "example-76",
        "noncs",
        "045.txt",
        "Koops Automation Systems",
        "Calvin",
        "Student",
        "mechanical",
    ),
    ExampleSource(
        "example-77",
        "noncs",
        "050.txt",
        "Fleis & VandenBrink",
        "Calvin",
        "Student",
        "civil",
    ),
    ExampleSource(
        "example-78",
        "noncs",
        "077.txt",
        "Bank of America",
        "Clemson",
        "Student",
        "finance",
    ),
    ExampleSource(
        "example-79", "noncs", "081.txt", "Deloitte", "Clemson", "Student", "finance"
    ),
    ExampleSource(
        "example-80",
        "noncs",
        "087.txt",
        "Morgan Stanley",
        "Clemson",
        "Student",
        "finance",
    ),
    ExampleSource(
        "example-81",
        "noncs",
        "124.txt",
        "First National Bank of Bastrop",
        "Texas A&M",
        "Student",
        "finance",
    ),
)
