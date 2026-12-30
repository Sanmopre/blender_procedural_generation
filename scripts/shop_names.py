"""What is written on the shops: invented names in the three languages of the styles. {S} surname, {N} first name, {P} saint or place, {Y} year.
Per trade and language: names (large), what stands below in small print, and the short word of a hanging sign."""

SURNAMES = {
    'es': 'Aranda Belmonte Carmona Dorado Escudero Fuentes Gallardo Herrera Iglesias Jurado Lozano Madrigal Navarro Olmedo Pastor Quintana Robles Salcedo Tejada Urbina Valverde Zamora Barroso Cordero Espejo Montalbán Peñalver Requena'.split(),
    'en': 'Abbott Barlow Carver Dunmore Ellery Fairley Garrick Hollis Ivers Jessop Kendrick Larkin Marlowe Norwood Osgood Prescott Quigley Radley Selwyn Thackeray Underhill Varley Whitcomb Yardley Bexley Harcourt'.split(),
    'de': 'Ahrens Bachmann Dorn Eberle Falk Gruber Hartwig Immel Jansen Kessler Lindner Maurer Nagel Oswald Pfeiffer Reuter Seidel Thalmann Ulrich Voss Winkler Zeller Brandl Hagedorn'.split(),
}
FIRST = {
    'es': 'Lola Curro Manuela Paco Rocío Antonio Carmela Pepa Julián Amparo Benito Inés Mateo Nieves Tomás Remedios Candela Adela'.split(),
    'en': 'Daisy Albert Clara Henry Mabel Oscar Ruby Walter Nell Edith Hugo Ivy Rosie Stanley'.split(),
    'de': 'Anna Karl Lotte Emil Greta Otto Frieda Hans Klara Fritz Hedi Paul Rosa Willi'.split(),
}
PLACES = {
    'es': 'San Roque|Santa Ana|del Carmen|San Blas|de la Plaza|del Mercado|Santa Lucía|San Telmo|del Pozo|de la Merced'.split(
        '|'
    ),
    'en': 'Bridge Street|Corner|Old Mill|Market|Riverside|Orchard|Station|Hill Top|Kings Lane|Harbour'.split('|'),
    'de': 'am Markt|am Tor|zur Linde|am Brunnen|an der Brücke|am Rathaus|im Hof|am Ring'.split('|'),
}


def _(names: str, subs: str, short: str) -> tuple[list[str], ...]:
    return (names.split('|'), subs.split('|') if subs else [], short.split('|'))


TEXT = {
    'pharmacy': dict(
        es=_(
            'Farmacia|Farmacia {S}|Farmacia {P}|Ldo. {S}',
            'Farmacia|análisis · dermofarmacia|abierto 12 horas|homeopatía · ortopedia',
            'FARMACIA',
        ),
        en=_(
            'Pharmacy|{S} Pharmacy|{P} Chemist|The Dispensary',
            'prescriptions · advice|chemist since {Y}|health & beauty',
            'CHEMIST',
        ),
        de=_(
            'Apotheke|{S} Apotheke|Löwen-Apotheke|Rosen-Apotheke|Hirsch-Apotheke',
            'Arzneimittel · Beratung|seit {Y}|Naturheilmittel',
            'APOTHEKE',
        ),
    ),
    'bakery': dict(
        es=_(
            'Panadería {S}|La Espiga|Horno {P}|El Obrador|La Tahona|Pan de {N}|Masa Madre',
            'pan · bollería · café|horno de leña desde {Y}|obrador propio|pan artesano',
            'PAN|HORNO',
        ),
        en=_(
            "{S} & Son|The Crusty Loaf|{P} Bakery|Flour & Salt|{N}'s Bakehouse|Rise",
            'bread · cakes · pies|bakers since {Y}|sourdough daily|bakery',
            'BAKERY|BREAD',
        ),
        de=_(
            'Bäckerei {S}|Backstube {S}|Brot & Zeit|Kornblume|Der Brotkorb',
            'Brot · Kuchen · Kaffee|Bäcker seit {Y}|Steinofenbrot',
            'BROT|BÄCKER',
        ),
    ),
    'pastry': dict(
        es=_(
            'Confitería {S}|La Dulcería|Pastelería {P}|Azúcar y Canela|Las Yemas|Dulce {N}',
            'tartas · bombones · yemas|casa fundada en {Y}|pastelería artesana',
            'DULCES|TARTAS',
        ),
        en=_(
            "Sugar & Spice|{N}'s Cakes|The Icing Room|{S} Patisserie|Crumb",
            'cakes · tarts · truffles|patisserie|cakes to order',
            'CAKES',
        ),
        de=_(
            'Konditorei {S}|Zuckerstück|Café {S}|Süße {N}|Tortenstube',
            'Torten · Pralinen|Konditorei seit {Y}',
            'TORTEN|KUCHEN',
        ),
    ),
    'bar': dict(
        es=_(
            'Bar {S}|Bar {N}|Casa {N}|Los Hermanos|El Rincón|La Esquina|Bar {P}|La Tapería|El Tapeo|Bar Avenida',
            'tapas · raciones · vinos|cocina casera|cañas y tapas|bocadillos · desayunos|desde {Y}',
            'BAR|TAPAS',
        ),
        en=_(
            "{N}'s Bar|The Corner Bar|Copper & Rye|Nightjar|The Snug|Bar {S}",
            'cocktails · small plates|beer & wine|open late',
            'BAR',
        ),
        de=_(
            "Weinstube {S}|Zum Eck|{N}'s Bar|Kleine Freiheit|Zur Laterne",
            'Bier · Wein · Vesper|warme Küche|gutbürgerlich',
            'BAR|BIER',
        ),
    ),
    'pub': dict(
        es=_(
            'Taberna {S}|La Bodeguilla|Taberna {P}|El Tonel|Cervecería {S}|La Cuba',
            'vinos y vermut de grifo|taberna desde {Y}|cerveza de barril',
            'TABERNA|VINOS',
        ),
        en=_(
            'The Red Fox|The Old Oak|The Crown & Anchor|The Black Swan|The Plough|The Kings Head|The Three Crows',
            'ales · food · fire|free house since {Y}|real ales & pies',
            'INN|ALES',
        ),
        de=_(
            'Zum Goldenen Hirsch|Zum Löwen|Ratskeller|Gasthaus {S}|Zur Post|Zum Bären|Braustüberl',
            'Gasthaus seit {Y}|Bier vom Fass|gute Stube',
            'BIER|GASTHAUS',
        ),
    ),
    'wine': dict(
        es=_(
            'Bodega {S}|Vinos {S}|La Vinoteca|El Corcho|Uva y Barrica|Bodegas {P}',
            'vinos a granel|vinos · licores · vermut|catas los jueves|desde {Y}',
            'VINOS',
        ),
        en=_(
            '{S} Wines|The Cork|Vine & Barrel|The Cellar Door', 'fine wines & spirits|wine merchants since {Y}', 'WINES'
        ),
        de=_('Weinhaus {S}|Vinothek|Rebe & Fass|Weinkeller {S}', 'Weine · Sekt · Brände|Weinhandel seit {Y}', 'WEIN'),
    ),
    'cafe': dict(
        es=_(
            'Café {S}|Café {P}|La Tostadora|Café Central|Molienda|El Desayuno|Café {N}',
            'desayunos y meriendas|café de tueste propio|churros con chocolate|café · té · tostadas',
            'CAFÉ',
        ),
        en=_(
            "The Daily Grind|{N}'s Café|Bean There|{S} & Co|Third Cup|The Kettle",
            'coffee · brunch · cake|roasted here|breakfast all day',
            'COFFEE|CAFÉ',
        ),
        de=_(
            'Café {S}|Kaffeehaus {S}|Röstwerk|Bohne & Blatt|Café {N}',
            'Kaffee · Kuchen · Frühstück|eigene Röstung',
            'CAFÉ|KAFFEE',
        ),
    ),
    'gelato': dict(
        es=_(
            'Heladería {S}|La Nevera|El Cucurucho|El Polo|Helados {N}|Copo de Nieve',
            'helados artesanos|horchata · granizados|desde {Y}',
            'HELADOS',
        ),
        en=_("Gelato {S}|Two Scoops|The Cone|{N}'s Ices", 'real dairy ice cream|made here daily', 'ICES|GELATO'),
        de=_('Eiscafé {S}|Eisdiele {N}|Eiszeit|Eis am Markt', 'hausgemachtes Eis|Eis · Waffeln · Kaffee', 'EIS'),
    ),
    'restaurant': dict(
        es=_(
            'Casa {S}|El Fogón|Mesón {P}|La Cazuela|Restaurante {S}|El Patio|La Brasa|Asador {S}',
            'cocina de mercado|carnes a la brasa|menú del día|arroces y pescados|desde {Y}',
            'MESÓN|MENÚ',
        ),
        en=_(
            "{S}'s Kitchen|The Copper Pot|Salt & Ember|The Olive Tree|Fig & Thyme|{N}'s Table",
            'seasonal kitchen|lunch & dinner|grill & wine|bistro',
            'EATS|BISTRO',
        ),
        de=_(
            'Restaurant {S}|Kochlöffel|Wirtshaus {S}|Salz & Pfeffer|Zum Ofen',
            'regionale Küche|Mittagstisch|seit {Y}',
            'KÜCHE',
        ),
    ),
    'greengrocer': dict(
        es=_(
            'Frutas {S}|La Huerta|Frutería {N}|El Naranjal|Frutas y Verduras|La Vega',
            'fruta de temporada|del campo a la mesa|frutas y verduras',
            'FRUTAS',
        ),
        en=_(
            "{S}'s Greens|The Green Barrow|{P} Fruit & Veg|The Apple Cart",
            'fruit & vegetables|fresh every morning',
            'FRUIT',
        ),
        de=_('Obst & Gemüse|Obst {S}|Der Gemüsekorb|{S} Frisches', 'täglich frisch|Obst · Gemüse · Kräuter', 'OBST'),
    ),
    'butcher': dict(
        es=_(
            'Carnicería {S}|Carnes {S}|Hnos. {S}|Carnicería {P}|La Dehesa',
            'ternera · cordero · ibérico|carnicería y charcutería|desde {Y}',
            'CARNES',
        ),
        en=_(
            '{S} Butchers|{S} & Sons|The Meat Hook|{P} Butcher',
            'family butchers since {Y}|beef · lamb · game',
            'BUTCHER',
        ),
        de=_(
            'Metzgerei {S}|Fleischerei {S}|Hofmetzger {S}',
            'eigene Schlachtung|Wurst · Fleisch · Schinken|seit {Y}',
            'METZGER',
        ),
    ),
    'deli': dict(
        es=_(
            'Jamones {S}|La Despensa|Quesos y Más|Casa del Jamón|Charcutería {S}|El Ibérico',
            'jamón · queso · embutidos|productos de la sierra|selección gourmet',
            'JAMÓN|QUESO',
        ),
        en=_(
            "{S}'s Deli|The Larder|Rind & Cure|The Pantry", 'cheese · ham · olives|fine foods since {Y}', 'DELI|CHEESE'
        ),
        de=_('Feinkost {S}|Käse {S}|Speisekammer|Genussladen', 'Käse · Schinken · Oliven|Feinkost seit {Y}', 'KÄSE'),
    ),
    'fishmonger': dict(
        es=_(
            'Pescadería {S}|La Lonja|Mariscos {S}|El Puerto|Pescados {N}',
            'pescado fresco del día|marisco · pescado · hielo',
            'PESCADO',
        ),
        en=_('{S} Fishmonger|The Wet Fish Shop|{P} Fish|Plaice & Co', 'landed this morning|fish & shellfish', 'FISH'),
        de=_('Fisch {S}|Fischhaus {S}|Kutterfisch', 'Fisch & Meeresfrüchte|täglich frisch', 'FISCH'),
    ),
    'grocery': dict(
        es=_(
            'Ultramarinos {S}|Coloniales {S}|Casa {S}|La Confianza|El Colmado|Ultramarinos {P}',
            'conservas · legumbres · café|coloniales desde {Y}|bacalao y conservas',
            'COLMADO',
        ),
        en=_(
            '{S} Provisions|The Village Store|General Store|{S} & Daughters',
            'provisions since {Y}|tea · coffee · dry goods',
            'STORES|TEA',
        ),
        de=_('Kolonialwaren {S}|Kaufladen {S}|Tante {N}', 'Lebensmittel seit {Y}|Kaffee · Tee · Gewürze', 'LADEN'),
    ),
    'minimarket': dict(
        es=_(
            'Alimentación {S}|Autoservicio {N}|Tu Compra|Super {P}|Express 24',
            'abierto todos los días|bebidas · pan · hielo|abierto hasta tarde',
            'SUPER|24 H',
        ),
        en=_(
            '{P} Mini Market|Corner Shop|Food & Wine|Late Stop',
            'open late|milk · bread · papers|off licence',
            'SHOP|LATE',
        ),
        de=_('Kaufladen {S}|Mini-Markt|Späti {N}|Markt am Eck', 'täglich geöffnet|Getränke · Snacks', 'MARKT|SPÄTI'),
    ),
    'florist': dict(
        es=_(
            'Floristería {S}|Flores {N}|El Jardín de {N}|La Rosaleda|Pétalos|Azahar|Flor de Lis',
            'ramos · plantas · bodas|flores frescas a diario|flores a domicilio',
            'FLORES',
        ),
        en=_(
            "{N}'s Flowers|Wild & Stem|The Potting Shed|Petal|{P} Florist",
            'bouquets · plants · weddings|fresh flowers daily',
            'FLOWERS',
        ),
        de=_('Blumen {S}|Blütenzauber|Blumen {N}|Wiesengrün|Rosenrot', 'Sträuße · Pflanzen|täglich frisch', 'BLUMEN'),
    ),
    'bookshop': dict(
        es=_(
            'Librería {S}|El Quijote|La Página|Librería {P}|Tinta y Papel|El Desván',
            'libros nuevos y usados|librería desde {Y}|libros · papelería',
            'LIBROS',
        ),
        en=_(
            '{S} Books|The Turned Page|Foxed & Bound|Chapter One|The Reading Room',
            'new & second hand|booksellers since {Y}',
            'BOOKS',
        ),
        de=_('Buchhandlung {S}|Bücherwurm|Die Seite|Lesezeichen', 'Bücher neu und alt|seit {Y}', 'BÜCHER'),
    ),
    'news': dict(
        es=_(
            'Prensa {S}|Papelería {S}|El Quiosco|Kiosco {N}|Papelería {P}',
            'prensa · revistas · chuches|papelería · fotocopias',
            'PRENSA',
        ),
        en=_('{S} News|Newsagent|The Paper Shop|{P} News', 'papers · sweets · cards|magazines · post', 'NEWS'),
        de=_('Zeitungen {S}|Kiosk {N}|Presse {S}', 'Zeitungen · Tabak · Lotto|Presse · Schreibwaren', 'PRESSE'),
    ),
    'tobacco': dict(
        es=_(
            'Estanco {S}|Tabacos|Expendeduría N.º 12|Tabacos {S}',
            'timbres · sellos · tabacos|regalos de fumador',
            'TABACOS',
        ),
        en=_('{S} Tobacconist|The Pipe Rack|Smoke & Leaf', 'cigars · pipes · snuff|since {Y}', 'TOBACCO'),
        de=_('Tabak {S}|Tabakwaren|Pfeifen {S}', 'Zigarren · Pfeifen|seit {Y}', 'TABAK'),
    ),
    'clothes': dict(
        es=_(
            'Modas {N}|{S} Moda|Boutique {N}|La Percha|Hilo Rojo|Modas {S}|Alma',
            'mujer · hombre · niños|moda y complementos|confección',
            'MODA',
        ),
        en=_(
            '{N} & Co|Thread|The Wardrobe|{S} Clothing|Linen & Wool|{N} Vintage',
            'women · men · children|clothing & accessories|vintage clothing',
            'MODE|STYLE',
        ),
        de=_('Mode {S}|{N} Moden|Kleiderschrank|Garderobe|Fadenlauf', 'Damen · Herren|Mode seit {Y}', 'MODE'),
    ),
    'shoes': dict(
        es=_(
            'Calzados {S}|Zapatería {S}|Pisadas|La Horma|Zapatos {N}',
            'zapatos · bolsos|calzado de piel desde {Y}',
            'CALZADOS',
        ),
        en=_('{S} Shoes|The Cobbler|Best Foot|Heel & Sole', 'shoes · boots · repairs|bootmakers since {Y}', 'SHOES'),
        de=_('Schuhhaus {S}|Schuhe {S}|Schritt für Schritt', 'Schuhe · Taschen|Schuhhaus seit {Y}', 'SCHUHE'),
    ),
    'haberdashery': dict(
        es=_(
            'Mercería {S}|La Aguja|Mercería {N}|Telas {S}|Botones y Lanas|El Dedal',
            'hilos · botones · telas|lanas y labores',
            'TELAS|LANAS',
        ),
        en=_(
            "{S} Fabrics|The Button Box|Needle & Thread|{N}'s Wool Shop",
            'fabrics · wool · buttons|haberdashers since {Y}',
            'WOOL|FABRICS',
        ),
        de=_('Stoffe {S}|Nadel & Faden|Wollstube {N}|Kurzwaren {S}', 'Stoffe · Wolle · Knöpfe', 'STOFFE|WOLLE'),
    ),
    'hairdresser': dict(
        es=_(
            'Peluquería {N}|Estilo {S}|Salón {N}|Tijeras|Rizos|{N} Estilistas',
            'señoras y caballeros|corte · color · peinado|unisex',
            'PELUQUERÍA|CORTE',
        ),
        en=_(
            'Hair by {N}|The Cutting Room|Curl Up|Salon {S}|Shear Bliss',
            'cut · colour · style|unisex salon',
            'HAIR|SALON',
        ),
        de=_(
            'Friseur {S}|Salon {N}|Haarscharf|Haarwerk|Schnittstelle',
            'Schnitt · Farbe · Styling|Damen & Herren',
            'FRISEUR|SALON',
        ),
    ),
    'barber': dict(
        es=_(
            'Barbería {S}|El Barbero|La Navaja|Barbería {N}|Caballeros',
            'corte y afeitado clásico|barberos desde {Y}',
            'BARBERÍA',
        ),
        en=_(
            "{S} Barbers|The Sharp Chair|{N}'s Barber Shop|Razor & Comb",
            "cuts & hot shaves|gentlemen's barber",
            'BARBER',
        ),
        de=_('Barbier {S}|Herrensalon {S}|Bart & Schnitt', 'Rasur · Haarschnitt|Herrenfriseur seit {Y}', 'BARBIER'),
    ),
    'jeweller': dict(
        es=_(
            'Joyería {S}|Relojería {S}|Joyas {N}|Oro y Plata|Platería {P}',
            'relojes · alianzas · plata|taller propio desde {Y}',
            'JOYERÍA|RELOJES',
        ),
        en=_(
            '{S} Jewellers|{S} & Daughters|The Gilded Hand|Silver & Stone',
            'rings · watches · repairs|since {Y}',
            'JEWELS',
        ),
        de=_('Juwelier {S}|Goldschmiede {S}|Uhren {S}', 'Schmuck · Uhren · Ringe|seit {Y}', 'JUWELIER|UHREN'),
    ),
    'hardware': dict(
        es=_(
            'Ferretería {S}|El Tornillo|Ferretería {P}|Suministros {S}|La Llave',
            'herramientas · pinturas · llaves|copias de llaves|desde {Y}',
            'LLAVES',
        ),
        en=_(
            '{S} Hardware|Nuts & Bolts|{S} Ironmongers|The Tool Shed',
            'tools · paint · keys cut|ironmongers since {Y}',
            'TOOLS|KEYS',
        ),
        de=_('Eisenwaren {S}|Werkzeug {S}|Schraube & Co', 'Werkzeug · Farben · Schlüssel', 'WERKZEUG'),
    ),
    'electronics': dict(
        es=_(
            'Electrónica {S}|Tele {S}|El Enchufe|Móvil Punto|Radio {S}',
            'televisión · móviles · reparación|reparamos tu móvil',
            'MÓVILES',
        ),
        en=_(
            '{S} Electrics|Phone Fix|Plug & Play|{S} Radio & TV',
            'phones · screens · repairs|repairs while you wait',
            'PHONES',
        ),
        de=_('Elektro {S}|Radio {S}|Handy Punkt', 'Fernseher · Handys · Reparatur', 'HANDY|RADIO'),
    ),
    'toys': dict(
        es=_(
            'Juguetería {S}|El Trompo|La Peonza|Juguetes {N}|El Caballito',
            'juguetes · juegos · regalos|jugando desde {Y}',
            'JUGUETES',
        ),
        en=_(
            "{N}'s Toy Box|The Wooden Horse|Tin Soldier|Spinning Top", 'toys · games · puzzles|toys since {Y}', 'TOYS'
        ),
        de=_('Spielwaren {S}|Der Kreisel|Spielzeugkiste|Schaukelpferd', 'Spielzeug · Spiele|seit {Y}', 'SPIELE'),
    ),
    'optician': dict(
        es=_('Óptica {S}|Óptica {P}|Buena Vista|Mirada', 'gafas · lentillas · audífonos|graduación gratuita', 'ÓPTICA'),
        en=_('{S} Opticians|Clearview|The Spectacle Maker|Eye & Lens', 'eye tests · frames · lenses', 'OPTICIAN|EYES'),
        de=_('Optik {S}|Augenblick|Brillen {S}|Sehwerk', 'Brillen · Kontaktlinsen · Sehtest', 'OPTIK'),
    ),
    'furniture': dict(
        es=_(
            'Muebles {S}|El Hogar|Casa y Luz|Casa Norte|Interiores {S}',
            'muebles · lámparas · decoración|hogar y descanso',
            'MUEBLES',
        ),
        en=_('{S} Interiors|Oak & Linen|The Sitting Room|Hearth', 'furniture · lighting · home', 'HOME'),
        de=_('Möbel {S}|Wohnwerk|Raum & Licht|Einrichtung {S}', 'Möbel · Leuchten · Wohnen', 'MÖBEL|WOHNEN'),
    ),
    'antiques': dict(
        es=_(
            'Antigüedades {S}|El Desván de {N}|La Almoneda|Rastro {S}',
            'compra y venta|muebles · relojes · arte|desde {Y}',
            'ANTIGUO',
        ),
        en=_(
            '{S} Antiques|The Old Curio|Past & Present|Relics', 'bought & sold|clocks · furniture · curios', 'ANTIQUES'
        ),
        de=_('Antiquitäten {S}|Trödelstube|Altes & Schönes', 'An- und Verkauf|Uhren · Möbel · Kunst', 'ANTIK'),
    ),
    'laundry': dict(
        es=_(
            'Lavandería {S}|Agua Clara|Lava y Listo|Tintorería {S}',
            'autoservicio 8 - 22 h|lavado · secado · planchado',
            'LAVANDERÍA',
        ),
        en=_('{P} Launderette|Bubbles|Wash & Go Round|Spin Cycle', 'self service 8 - 10|wash · dry · iron', 'LAUNDRY'),
        de=_('Waschsalon {S}|Schaum & Co|Reinigung {S}', 'Selbstbedienung 6 - 22 Uhr|Waschen · Trocknen', 'WASCHEN'),
    ),
    'estate': dict(
        es=_('Inmobiliaria {S}|Tu Casa|{S} Fincas|Pisos {P}', 'venta · alquiler · gestión|pisos y locales', 'PISOS'),
        en=_(
            '{S} Estates|{S} & Partners|Home Key|{P} Lettings', 'sales · lettings|estate agents since {Y}', 'LETTINGS'
        ),
        de=_('Immobilien {S}|{S} Wohnen|Schlüsselfertig', 'Kauf · Miete · Verwaltung', 'WOHNUNG'),
    ),
    'music': dict(
        es=_(
            'Discos {S}|El Surco|Vinilo|Música {S}|La Aguja Azul',
            'vinilos · cedés · guitarras|discos nuevos y usados',
            'DISCOS',
        ),
        en=_(
            'Groove Records|{S} Music|Side B|The Record Shop',
            'vinyl · tapes · guitars|new & used records',
            'VINYL|MUSIC',
        ),
        de=_('Plattenladen {S}|Musikhaus {S}|Rille|B-Seite', 'Vinyl · Gitarren · Noten', 'MUSIK'),
    ),
    'spices': dict(
        es=_(
            'Especias {S}|La Alacena|Hierbas y Té|El Azafrán|Herbolario {N}',
            'especias · té · infusiones|a granel desde {Y}',
            'TÉ|ESPECIAS',
        ),
        en=_(
            '{S} Tea & Spice|The Tea Chest|Saffron|Leaf & Seed',
            'teas · spices · herbs|tea merchants since {Y}',
            'TEA|SPICE',
        ),
        de=_('Teehaus {S}|Gewürze {S}|Kräuterstube|Safran', 'Tee · Gewürze · Kräuter', 'TEE'),
    ),
    'souvenirs': dict(
        es=_(
            'Recuerdos {N}|Souvenirs {S}|Artesanía {S}|El Recuerdo',
            'regalos · cerámica · postales|artesanía local',
            'REGALOS',
        ),
        en=_("{N}'s Gifts|The Gift Shop|Keepsakes|{P} Gifts", 'gifts · cards · crafts|local crafts', 'GIFTS'),
        de=_('Andenken {S}|Geschenke {N}|Souvenirs {S}', 'Geschenke · Postkarten', 'GESCHENKE'),
    ),
    'vacant': dict(es=_('', '', ''), en=_('', '', ''), de=_('', '', '')),
}


def name(trade, lang, rnd):
    """-> (name, small print, short word)"""
    big, small, short = TEXT[trade].get(lang) or TEXT[trade]['en']

    def fill(t):
        return (
            t.replace('{S}', rnd.choice(SURNAMES[lang]))
            .replace('{N}', rnd.choice(FIRST[lang]))
            .replace('{P}', rnd.choice(PLACES[lang]))
            .replace('{Y}', str(rnd.randrange(1887, 1988)))
        )

    return fill(rnd.choice(big)), fill(rnd.choice(small)) if small else None, rnd.choice(short)
