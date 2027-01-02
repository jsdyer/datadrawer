// Reviewed public destinations. Only carry identifiers supported by the receiving tool.
const titles = {
  retrocomputerstore: "Retro Computer Store",
  servicepromise: "Service Promise",
  borderpulse: "Border Pulse",
  depotfinder: "Depot Finder",
  fuelwindow: "Fuel Window",
  releasereceipt: "Release Receipt",
  priceatlas: "Canadian Grocery Price Comparison",
  springclock: "Spring Clock",
  campcalendar: "Camp Calendar",
  routearchaeologist: "Route Archaeologist",
  paperchequetrail: "Paper Cheque Trail",
  insolvencyatlas: "Insolvency Atlas",
  strangeskies: "Strange Skies Canada",
  maplegarage: "Maple Garage",
  ispreportcard: "ISP Report Card",
  voterecord: "Vote Record",
  museumdrawer: "Museum Drawer",
  museumatlas: "Museum Atlas",
  signalrelics: "Signal Relics",
  paygrid: "Pay Grid",
  schoolcompass: "SchoolCompass",
  granttrail: "Grant Trail",
  pipepulse: "Pipe Pulse",
  corporateghosts: "Corporate Ghosts",
  shipwrecks: "Shipwreck Explorer",
  dispatchledger: "Dispatch Ledger",
  marketshadows: "Market Shadows",
  "inflation-basket": "Inflation Basket",
  gamblingregulatorwatch: "Gambling Regulator Watch",
  budgetmirror: "Budget Mirror",
  recallradar: "Recall Radar",
  disclosureatlas: "Disclosure Atlas",
  atip: "ATIP Records Explorer",
  atipmetrics: "ATIP Metrics",
  roadpulse: "Road Pulse",
  "asn-canada": "ASN Canada",
  backbonecompare: "Backbone Compare",
  packagepulse: "Package Pulse",
  dependencyxray: "Dependency X-Ray",
  violationsheet: "Violation Sheet",
  oceanobservatory: "Ocean Observatory",
  respiratoryseasons: "Respiratory Seasons",
  dincompare: "DIN Compare",
  saraatlas: "SARA Atlas",
  wordweave: "Word Weave",
  trailglass: "Trailglass",
  tidereceipt: "Tide Receipt",
  snowcourses: "Snow Courses",
  skyarchive: "Sky Archive Explorer",
  seabusclock: "SeaBus Clock",
  researchledger: "Research Ledger",
  quakeecho: "Quake Echo",
  metroeconomy: "Metro Economy",
  heatbench: "Heat Bench",
  mintmarks: "Mint Marks",
  doctorcompass: "Doctor Compass",
  fraudpulse: "FraudPulse Canada",
  inspectiontrail: "Inspection Trail",
  lobbytrail: "Lobby Trail",
  planehere: "Plane Here",
  harvestcompare: "Harvest Compare",
  waitatlas: "Wait Atlas",
  patentattic: "Patent Attic",
  petnamewaves: "Pet Name Waves",
  sciencearcade: "Science Arcade",
  planetpapers: "Planet Papers",
  slowweb: "Slow Web",
  ferrycountss: "Ferry Counts",
  cityglow: "City Glow",
  clockchanges: "Clock Changes",
  eclipseatlas: "Eclipse Atlas",
  iceweeks: "Ice Weeks",
  lakeprofiles: "Lake Profiles",
  prefixdiary: "Canadian Phone Prefix Lookup",
  petitionpulse: "Petition Pulse",
  radarscenes: "Radar Scenes",
  licencestreets: "Licence Streets",
  mergerdiary: "Merger Diary",
  powerreturn: "Power Return",
  bankfamily: "Bank Family",
  obsiledger: "OBSI Ledger",
  tuitiontrail: "Tuition Trail",
  researchgrants: "Research Grants",
  processinghistory: "IRCC Processing Time History",
  recreationatlas: "Recreation Atlas",
  "ix-ledger": "IX Ledger",
  maplehosting: "Maple Hosting Index",
  "rack-recipes": "Rack Recipes",
  contractpatterns: "Contract Patterns",
  bidwindow: "Bid Window",
  airpair: "Air Pair",
  atlanticdial: "Atlantic Dial",
  auroratrace: "Aurora Trace",
  bankrates: "BankRate Lab",
  bikecounts: "Bike Counts",
  bookgraveyard: "Book Graveyard",
  ephemeraatlas: "Ephemera Atlas",
  broadbandatlas: "Broadband Atlas",
  buildingreport: "Building Report",
  businessbench: "Business Bench",
  canadian78s: "Canadian 78s",
  "cancon-atlas": "CanCon Atlas",
  canopycensus: "Canopy Census",
  carecompass: "Care Compass",
  "ccts-ledger": "CCTS Ledger",
  "census-lens": "Census Lens",
  charttimemachine: "Chart Time Machine",
  collisionledger: "Collision Ledger",
  crtcfile: "CRTC File",
  dockdiary: "Dock Diary",
  "domain-biography": "Website History & Domain Check",
  domainalmanac: "Domain Market Almanac",
  exportneighbours: "Export Neighbours",
  trawldeck: "Trawl Deck",
  "federal-property-atlas": "Federal Property Atlas",
  firefootprints: "Fire Footprints",
  flightweather: "Flight Weather",
  formatshift: "Format Shift",
  fxreceipt: "Currency Converter & Card Charge Comparison",
  govtrackercensus: "Gov Tracker Census",
  gridpulse: "Grid Pulse",
  gridreceipt: "Grid Receipt",
  halifaxnext: "Halifax Next",
  halifaxtimelens: "Halifax Time Lens",
  harbournow: "Harbour Now",
  highwayframe: "Highway Frame",
  "housing-pulse": "Housing Pulse",
  importtrail: "Import Trail",
  internetbills: "Internet Bills",
  langleychanges: "Langley Changes",
  libraryworkbench: "Library Workbench",
  lmiatrail: "LMIA Trail",
  mainstreetcensus: "Main Street Census",
  metermath: "Meter Math",
  movebench: "Move Bench",
  namewaves: "Name Waves",
  nightfinder: "Nightfinder",
  occurrenceatlas: "Occurrence Atlas",
  parkvisits: "Park Visits",
  pollutantledger: "Pollutant Ledger",
  prairiegrain: "Prairie Grain",
  railcrossings: "Rail Crossings",
  rinkweather: "Rink Weather",
  riverpulse: "River Pulse",
  sameflight: "Same Flight",
  screenplaces: "Screen Places",
  screenradar: "Screen Radar",
  sightlines: "Sightlines",
  skygeometry: "Sky Geometry",
  stormtracks: "Storm Tracks",
  sunledger: "Sun Ledger",
  telecompulse: "Telecom Pulse",
  scorecard: "Scorecard",
  terminalpulse: "Terminal Pulse",
  trackerxray: "Tracker X-Ray",
  transitreceipt: "Transit Receipt",
  tripbrief: "Trip Brief",
  wagewindow: "Wage Window",
  weatherarchive: "Weather Archive",
  winterroadcalendar: "Winter Road Calendar",
  yesterdaysgroceries: "Yesterday’s Groceries",
};
// Only identify a supplying tool when the collector actually reads its export.
// Keep related suggestions independent of this register.
const suppliers = {
  iqaluiteggs: "priceatlas",
  borderstandards: "borderpulse",
  ssctarget: "servicepromise",
  bcclosures: "roadpulse",
  albertaprograms: "carecompass",
  localmovements: "planehere",
  springdates: "springclock",
  campdays: "campcalendar",
  fraserpeaks: "snowcourses",
  canolashare: "harvestcompare",
  cordisstarts: "researchgrants",
  uslobbyreports: "lobbytrail",
  medtitles: "researchledger",
  scititles: "researchledger",
  routetables: "routearchaeologist",
  petlicences: "petnamewaves",
  parkcounts: "parkvisits",
  fees: "tuitiontrail",
  grocer: "yesterdaysgroceries",
  glow: "cityglow",
  christmassnow: "weatherarchive",
  radar: "radarscenes",
  streets: "licencestreets",
  mergers: "mergerdiary",
  outages: "powerreturn",
  petitions: "petitionpulse",
  clocks: "clockchanges",
  ports: "ix-ledger",
  webeditions: "govtrackercensus",
  webdomains: "govtrackercensus",
  webcookies: "govtrackercensus",
};
export function origin(k) {
  const id = suppliers[k];
  return typeof id === "string" ? { id, title: titles[id] } : null;
}
const guides = {
  cfsplus: {
    retrocomputerstore: "Browse historical Canadian computer prices in newspaper ads.",
    broadbandatlas: "Explore internet coverage across Canada.",
  },
  iqaluiteggs: { priceatlas: "Check the worksheet cells for a dozen large eggs or compare another community." },
  borderstandards: { borderpulse: "Compare this crossing with the same month a year earlier." },
  ssctarget: { servicepromise: "Check the monthly result against the fiscal year to date." },
  bcclosures: { roadpulse: "Read the November reports for Highway 3 across British Columbia." },
  albertaprograms: { carecompass: "Explore Alberta’s published listings and licensed capacity by community." },
  caemissions: { pollutantledger: "See what individual facilities report. Their coverage differs from the national inventory." },
  measures: { fuelwindow: "Explore fuel prices separately from retail pump inspections." },
  railfreight: { prairiegrain: "Compare wheat and canola deliveries by crop year and shipping point." },
  cametals: { importtrail: "Explore imported metal products by country of origin." },
  camineraltrade: { importtrail: "Follow Canadian imports by product. Trade values and tonnage measure different things." },
  onbuildingenergy: { libraryworkbench: "Look up visits and circulation at Toronto branches." },
  onbuildingghg: { libraryworkbench: "Look up visits and circulation at Toronto branches." },
  wastedisposal: { depotfinder: "Find a local place to return items." },
  wastediversion: { depotfinder: "Find a local place to return items." },
  wasteearlier: { depotfinder: "See where to return items today." },
  wastesectors: { depotfinder: "See where to return items today." },
  pwtoutput: { metroeconomy: "Compare economic output across Canadian metropolitan areas." },
  pwtliving: { "census-lens": "Look at household incomes in Canadian communities." },
  pwtlabour: { businessbench: "Compare labour costs across Canadian industries." },
  cawages: { wagewindow: "Compare pay for a specific job across Canadian regions." },
  nsvisits: { parkvisits: "See how visits to national parks have changed." },
  nsroomnights: { halifaxtimelens: "Explore historical images of Halifax." },
  nscruise: { halifaxtimelens: "Explore the history of Halifax and its waterfront." },
  carents: { "housing-pulse": "Compare recent advertised apartment rents by city." },
  cavacancy: { "housing-pulse": "Explore recent rents and market comparisons." },
  cahousing: { "housing-pulse": "Explore Canadian housing construction by province." },
  nsboardings: { terminalpulse: "Explore annual passenger traffic at Halifax Stanfield." },
  brazilprices: {
    "inflation-basket": "Change the weights in a Canadian shopping basket.",
    yesterdaysgroceries: "Compare Canadian grocery prices over time.",
  },
  argprices: {
    "inflation-basket": "Explore the effect of a different household budget.",
    bankrates: "Look up a Canadian dollar exchange rate by date.",
  },
  sarbrates: {
    scorecard: "See how often forecasters anticipated the Bank of Canada’s decision.",
    bankrates: "Compare exchange rates around a decision date.",
  },
  morocco: {
    terminalpulse: "Compare the seasonality of passenger traffic at airports.",
    tripbrief: "Plan a trip and check official travel information.",
  },
  dhshomes: {
    broadbandatlas: "Explore internet coverage in Canada.",
    telecompulse: "Compare Canadian telecom indicators.",
  },
  localcpi: { "inflation-basket": "See how your spending mix changes the Canadian inflation rate." },
  islandstats: { trawldeck: "Compare reported landings with the seasonality of apparent fishing effort." },
  oilpace: { gridpulse: "Compare electricity generation by source in Canadian provinces." },
  estsales: { exportneighbours: "Explore Canadian trading partners using customs data." },
  banknotes: { bankrates: "Look up the exchange rate between Canadian dollars and yen on a given date." },
  municipalshare: { "census-lens": "Look up population and housing in a Canadian municipality." },
  mycars: { maplegarage: "Look up a vehicle and its Canadian fuel ratings." },
  asiaprices: { "inflation-basket": "Try a different spending mix in a Canadian household budget." },
  annualcpi: { "inflation-basket": "See how spending weights affect a Canadian basket." },
  drcmines: { exportneighbours: "Explore Canada’s trading partners for metals." },
  older65: { "census-lens": "Explore age groups in a Canadian community." },
  under15: { "census-lens": "Look up a community’s share of children." },
  density: { "census-lens": "Compare the population density of Canadian communities." },
  manufacturing: { importtrail: "Trace the goods Canada imports." },
  remittances: { bankrates: "Check the Canadian dollar exchange rate on a date." },
  jplaws: { disclosureatlas: "Explore public Canadian records by source." },
  eurocad: { bankrates: "Look up a daily Canadian dollar quote." },
  rubles: { bankrates: "Check which currencies the Bank of Canada tracks." },
  pricepace: {
    "inflation-basket": "See how different spending patterns affect a Canadian shopping basket.",
    yesterdaysgroceries: "Look up Canadian grocery prices by product and date.",
  },
  andesrates: {
    bankrates: "Compare Canadian dollar exchange rates on specific dates.",
    scorecard: "Check forecasts against the Bank of Canada’s published rate decisions.",
  },
  nordicbirths: {
    namewaves: "Look up the baby names parents chose that year.",
    "census-lens": "Explore age groups in a Canadian community.",
  },
  localmovements: {planehere: "Separate local flights from itinerant traffic and check monthly counts."},
  springdates: {springclock: "Compare the same signal across two provinces or try guessing which came first."},
  campdays: {campcalendar: "See the distribution of booking times at individual parks in Nova Scotia."},
  fraserpeaks: {snowcourses: "Inspect the full snow season at the mountain station."},
  canolashare: {harvestcompare: "Compare provincial harvests in tonnes, hectares and yield."},
  cordisstarts: {researchgrants: "Find individual EU projects and see their Canadian partners."},
  uslobbyreports: {lobbytrail: "Compare U.S. filing types and open the original lobbying reports."},
  medtitles: {researchledger: "Check your own topic in PubMed and follow references between papers."},
  scititles: {researchledger: "Compare the same title phrase in SciX and PubMed."},
  routetables: {routearchaeologist: "Replay snapshots and compare two collectors across IPv4 and IPv6."},
  freezing: {weatherarchive: "Look up a date in Weather Archive.", rinkweather: "Compare outdoor rink conditions in Montréal."},
  dayminutes: { seabusclock: "See how the time of day affects Vancouver ferry trips." },
  socialtime: { metroeconomy: "Follow employment and working hours by region." },
  thaidebt: { bankrates: "Compare Thai and Canadian policy rates on the Thai announcement date." },
  debtservice: { bankrates: "Explore Canadian interest rates alongside quarterly debt payments." },
  dayclock: {
    clockchanges: "Explore how local clocks change during the year.",
    seabusclock: "See which hours are busiest on the SeaBus.",
  },
  solarplaces: {
    gridpulse: "Compare electricity production by province.",
    heatbench: "Explore home heating energy use.",
  },
  landmotion: {
    quakeecho: "Explore recorded earthquakes.",
    tidereceipt: "Explore local water levels and tides.",
  },
  terrainlines: {
    trailglass: "Examine BC trail maps.",
    sightlines: "Compare heights on a city skyline.",
  },
  telescopeweek: {
    skyarchive: "Compare individual observations from other telescopes.",
    planetpapers: "Explore published exoplanet discoveries.",
  },
  cropmaps: {
    radarscenes: "Compare Canadian radar imagery on two dates.",
  },
  gdprevisions: {
    releasereceipt: "Follow separate monthly GDP releases and their revisions.",
    metroeconomy: "Explore employment in Canadian cities.",
  },
  wordhistory: {
    bookgraveyard: "Explore books from the past.",
    wordweave: "Explore the words in your own text.",
  },
  solarradio: {
    skygeometry: "Explore the sky from a Canadian city.",
    sciencearcade: "Experiment with light and waves.",
  },
  fireballs: { nightfinder: "Explore the Ontario fireball reconstruction." },
  orbitpace: { nightfinder: "Follow historical spacecraft across the sky." },
  gaobids: { bidwindow: "Find current Canadian tenders.", contractpatterns: "Follow changes in Canadian contract disclosures." },
  fcc: { "ccts-ledger": "See how Canadian telecom complaints are reported." },
  researchers: { researchledger: "Explore individual research projects in Canada." },
  disasterimpact: { firefootprints: "Explore mapped wildfire footprints in Canada.", quakeecho: "Explore historical earthquakes separately from the reported impacts." },
  uniondensity: { metroeconomy: "Compare employment across Canadian cities." },
  displacement: { "census-lens": "Explore population and immigration measures in Canadian census profiles." },
  homiciderate: { violationsheet: "Explore police-reported crime in Canada." },
  dptcoverage: { dincompare: "Look up Canadian vaccine products and their registration records." },
  healthyears: { respiratoryseasons: "Explore one aspect of population health through Canadian respiratory surveillance." },
  seaparks: { oceanobservatory: "See conditions recorded in Canadian waters.", saraatlas: "Explore Canadian species at risk." },
  researchshare: { researchgrants: "Explore individual Canadian research grants." },
  signal4: { broadbandatlas: "Explore Canadian coverage maps." },
  signal5: { broadbandatlas: "Explore Canadian coverage maps." },
  importtariffs: { importtrail: "Explore what Canada imports." },
  youthwork: { metroeconomy: "Explore employment in Canadian cities." },
  websize: { "domain-biography": "Explore the archived history of one website." },
  webprotocol: { govtrackercensus: "Inspect the connections made by Canadian government sites." },
  weblanguages: { wordweave: "Explore the words in your own text." },
  webfetch: { "domain-biography": "Look for saved copies of a particular website." },
  webweight: {
    slowweb: "Experience a slow connection with illustrated postcards.",
    govtrackercensus: "See what government sites load.",
  },
  papertitles: {
    researchledger: "Browse Canadian research by topic.",
    researchgrants: "Explore Canadian research funding.",
    sciencearcade: "Try a quantum experiment.",
  },
  bcsnow: {
    snowcourses: "Follow a winter at one snow station.",
    riverpulse: "Explore river measurements.",
  },
  moonlight: {
    eclipseatlas: "Watch the Moon move across the Sun in a local eclipse.",
    skygeometry: "Explore the sky from a Canadian city.",
  },
  fremont: { bikecounts: "Compare cycling counts in Canadian cities." },
  ontariomonths: {
    namewaves: "Find popular baby names by year.",
    "census-lens": "Explore the age distribution where you live.",
  },
  usnotes: {
    mintmarks:
      "Explore Canadian coin production by year. Mintage counts newly made coins.",
  },
  petlicences: {
    petnamewaves:
      "Compare this name for cats and dogs, then browse the rankings for the selected year.",
    namewaves: "Look for the same name among Canadian babies.",
  },
  parkcounts: {
    parkvisits:
      "Open this site and fiscal year, then compare another park or historic site.",
  },
  fees: {
    tuitiontrail:
      "Compare this field, place and academic year with another province.",
  },
  grocer: {
    yesterdaysgroceries:
      "Put this item on a receipt for the selected year and change the basket.",
  },
  ozone: {
    sciencearcade:
      "Change an ozone column and see how an idealized beam fades through it.",
  },
  perimeter: {
    sciencearcade:
      "Try a quantum computer or explore the Canadian research behind the experiments.",
  },
  planets: {
    sciencearcade: "Try a simulated transit or bend light with gravity.",
    planetpapers: "Inspect real observations of exoplanets.",
  },
  islands: {
    ferrycountss:
      "Explore Halifax and Vancouver passenger counts. Toronto measures tickets separately.",
    harbournow: "Follow vessel observations in Canadian harbours.",
  },
  christmassnow: {
    weatherarchive:
      "Open this station, year and measure in the Christmas calendar.",
  },
  pantry: { yesterdaysgroceries: "See what groceries used to cost." },
  hadcet: { weatherarchive: "Look up historical weather in Canada." },
  clocks: { clockchanges: "Replay the clock changes around this date." },
  glow: {
    cityglow:
      "Compare this reporting area with another one and explore Canadian night maps.",
  },
  radar: {
    radarscenes:
      "Put this radar date on the right and slide between two passes.",
  },
  streets: {
    licencestreets: "Walk this street by address in the selected licence year.",
  },
  petitions: {
    petitionpulse:
      "Open this petition, its deadline, regional counts and any government response.",
  },
  mergers: {
    mergerdiary: "Inspect the parties and outcome in this report year.",
    contractpatterns: "Look for contracts involving one of the parties.",
  },
  outages: {
    powerreturn:
      "Follow individual estimates and check one against a known return time.",
    gridpulse: "Explore the electricity mix by region.",
  },
  courses: {
    tuitiontrail: "Compare the cost of studying over time.",
    researchgrants: "Explore research funded at the university.",
  },
  standards: {
    processinghistory:
      "Follow published immigration processing times across dated checks.",
    govtrackercensus:
      "Inspect the websites people use to reach public services.",
  },
  publicjobs: {
    wagewindow: "Check pay for a related occupation by region.",
    bidwindow: "Explore the work departments put out to tender.",
  },
  particles: {
    firefootprints: "Check mapped fire history near the station.",
    airpair: "Compare conditions across monitoring locations.",
  },
  swim: { recreationatlas: "Look for public recreation facilities." },
  ports: {
    "ix-ledger": "Follow this port across the Vancouver fee schedules.",
    maplehosting: "Explore Canadian hosting providers.",
  },
  rackrates: {
    maplehosting: "Explore the Canadian hosting sample.",
    "rack-recipes": "Plan the services you would run.",
    "ix-ledger": "Compare a different infrastructure cost, exchange port fees.",
  },
  checkpointtime: {
    terminalpulse: "See how passenger traffic changed at this airport.",
    flightweather: "Compare visibility, wind and cloud at Canadian airports.",
  },
  dropday: {
    domainalmanac: "Explore reported resale prices by extension.",
    "domain-biography":
      "Pick a domain and look for earlier versions of its website.",
  },
  jobbank: {
    wagewindow: "Look up pay for an occupation across regions.",
    lmiatrail:
      "See which employers received positive foreign worker decisions.",
  },
  licences: {
    licencestreets:
      "Look up a Vancouver street and compare two years at each address.",
    mainstreetcensus: "Find places where the same industry stands out.",
    businessbench: "Compare revenue and expenses within an industry.",
  },
  parkingspaces: {
    metermath:
      "Try the cost of the same parking stay under different city rates.",
    dockdiary: "Explore hourly availability at Canadian bike stations.",
  },
  provincialland: {
    "federal-property-atlas":
      "Find nearby land and buildings held by federal agencies.",
  },
  webeditions: {
    govtrackercensus:
      "Inspect the requests and cookies from the selected visit.",
    trackerxray: "Compare the network requests in your own browser captures.",
  },
  pop: {
    "census-lens":
      "Compare age groups, households and housing in the 2021 Census.",
    "housing-pulse": "Follow rent, construction and earnings across Canada.",
  },
  bcmun: {
    "census-lens":
      "Explore local households and age groups in the 2021 Census.",
    "housing-pulse": "See monthly property transfers in BC.",
  },
  vanpermits: {
    buildingreport: "Look up city records for a Vancouver rental address.",
    sightlines: "Explore the views Vancouver protects as buildings get taller.",
  },
  tpl: {
    libraryworkbench:
      "See what you can make at Toronto and other public libraries.",
    bookgraveyard: "Open a passage from a Canadian classic.",
  },
  loans: {
    libraryworkbench:
      "See what you can make at Toronto and other public libraries.",
    bookgraveyard: "Open a passage from a Canadian classic.",
  },
  cards: {
    libraryworkbench:
      "See what you can make at Toronto and other public libraries.",
    bookgraveyard: "Open a passage from a Canadian classic.",
  },
  gbroaddeaths: { collisionledger: "Explore Canadian road collision records and their reporting coverage." },
  gbvehicles: { roadpulse: "Look up Canadian highway traffic counts." },
  euaviation: { terminalpulse: "Explore passenger traffic at Canadian airports." },
  oecdhours: { businessbench: "Compare the finances of Canadian industries by size." },
  aufoi: { atipmetrics: "Compare Canadian federal access-to-information requests and processing." },
  audisclosures: { atip: "Search released Canadian federal access request summaries." },
  aubodies: { disclosureatlas: "Explore disclosures by Canadian federal organizations." },
  aucontracts: { contractpatterns: "Explore Canadian federal procurement disclosures." },
  tednotices: { bidwindow: "Explore Canadian public tender opportunities." },
  eusafety: { recallradar: "Compare recall notices from Canadian authorities." },
  eucouncil: { atipmetrics: "Explore Canadian federal access-to-information statistics." },
  ukspending: { budgetmirror: "Explore Canadian public spending and its sources." },
  ukgamingduty: { gamblingregulatorwatch: "Explore Canadian gambling regulators and their published records." },
  fdicbalance: { bankfamily: "Explore the institutions behind Canadian banking brands." },
  eurohicp: { "inflation-basket": "Compare how price changes affect a Canadian shopping basket." },
  eeaindustry: { pollutantledger: "Explore pollutant releases reported by Canadian facilities." },
  bgsquakes: { quakeecho: "Explore how shaking varied with distance in a Canadian earthquake." },
  eucncodes: { importtrail: "Explore which goods Canada imports and where they come from." },
  ukfos: { obsiledger: "Compare banking complaints reported by Canada’s OBSI and check its coverage notes." },
  uklobbyists: { lobbytrail: "Explore federal and Toronto lobbying disclosures under Canadian registration rules." },
  eucrashares: { marketshadows: "Explore another securities regulator’s published market statistics in Canada." },
  wdtkmilestones: { atip: "Search released summaries of Canadian federal access requests." },
  cacsi: { dispatchledger: "See what changed most in Halifax police reports. Compare daily calls, traffic tickets and recorded offences by agency, or switch between patrol division counts and rates per 1,000 residents.", "census-lens": "Compare 2021 Census community profiles or see how the numbers of children and seniors changed across Canadian metropolitan areas." },
  cahealthspend: { waitatlas: "Look up published surgery waits, explore Québec waiting lists and browse historical Ontario queues. Nine provinces have records, with different dates and measures." },
  bclibvisits: { libraryworkbench: "Compare library 3D printing times and costs in Halifax, Oakville, Richmond and Toronto, or plan a tape transfer in Vancouver." },
  castudypermits: { processinghistory: "Compare monthly volumes for new study permits with earlier years and inspect Canadian wait estimates." },
  chsareas: { shipwrecks: "Explore Canadian shipwreck records by vessel, place and year, with maps for Nova Scotia, Tobermory and Vancouver Island." },
  torontocsi: { dispatchledger: "See what changed most in Halifax police reports. Compare daily calls, traffic tickets and recorded offences by agency, or switch between patrol division counts and rates per 1,000 residents." },
  uksearches: { dispatchledger: "See what changed most in Halifax police reports. Compare daily calls, traffic tickets and recorded offences by agency, or switch between patrol division counts and rates per 1,000 residents." },
  wamedicaid: { doctorcompass: "Choose a province or territory to find the official route to primary care. Check a physician separately with the regulator that covers the practice." },
  imlsvisits: { libraryworkbench: "Compare library 3D printing times and costs in Halifax, Oakville, Richmond and Toronto, or plan a tape transfer in Vancouver." },
  encsource: { shipwrecks: "Explore Canadian shipwreck records by vessel, place and year, with maps for Nova Scotia, Tobermory and Vancouver Island." },
  noaacharts: { shipwrecks: "Explore Canadian shipwreck records by vessel, place and year, with maps for Nova Scotia, Tobermory and Vancouver Island." },
  leiregistrations: { corporateghosts: "Search federal corporations by name, business number or office province. Explore selected provincial registrations, co-ops, non-profits and money services records." },
  uscismedians: { processinghistory: "Compare Canadian visa and permit estimates by country and date. See earlier highs and lows, learn how IRCC measures processing time and compare temporary hiring fees." },
  phmsaincidents: { pipepulse: "See how Canadian crude oil leaves by pipeline, rail and ship. Compare monthly Trans Mountain and Keystone flows, products and capacity." },
  cerincidents: { pipepulse: "See how Canadian crude oil leaves by pipeline, rail and ship. Compare monthly Trans Mountain and Keystone flows, products and capacity." },
  cpscrecalls: { recallradar: "Compare Canadian recall and safety notices over the same months in three years. Explore the Salmonella spike or check a vehicle or child car seat." },
  artsgrants: { granttrail: "Look up who received federal grants and contributions in selected Canadian programs. Search a recipient, city, riding or agreement number." },
  atlanticseasons: { stormtracks: "Replay Atlantic storm tracks and compare how high the water rose above predicted tides during Fiona and Dorian." },
  ukrouteing: { oceanobservatory: "Follow oxygen and water temperature readings from Canadian ocean sensors. Pick a point on the chart, find the highest or lowest saved reading and compare sites by depth." },
  gmcentrants: { doctorcompass: "Choose a province or territory to find the official route to primary care. Check a physician separately with the regulator that covers the practice." },
  flunetcanada: { respiratoryseasons: "Compare flu, RSV and COVID-19 test positivity in all ten provinces and three territories. Inspect weekly detections and tests, or compare peaks in completed seasons." },
  ipedsheadcounts: { schoolcompass: "Find schools in all ten provinces. Compare directory entries and check attendance boundaries in Surrey and Vancouver." },
  studyenrol: { schoolcompass: "Find schools in all ten provinces. Compare directory entries and check attendance boundaries in Surrey and Vancouver." },
  ostiwaves: { researchledger: "Browse Canadian research by topic or university. Follow shared awards and related papers, check for corrections and open copies, or search Crossref by title, author or DOI." },
  tcvehiclefile: { recallradar: "Look up Canadian vehicle and child car seat recall notices." },
  canroadcasualties: { collisionledger: "Compare road collision fatality and injury rates in Canadian provinces and territories by year, population, distance driven or licensed drivers." },
  canrecallupdates: { recallradar: "Compare Canadian recall and safety notices over the same months in three years. Explore the Salmonella spike or check a vehicle or child car seat." },
  dinmarketdates: { dincompare: "Look up a Canadian medicine by name or Drug Identification Number (DIN). Compare Health Canada records and public drug plan listings in BC, Saskatchewan, Ontario, New Brunswick and Nova Scotia." },
  federalworkforce: { paygrid: "Find historical federal salaries by job or code, from border services and nursing to engineering and IT. Compare two dates, two jobs or the steps closest to a target." },
  cafcreports: { fraudpulse: "Explore Canadian fraud reports, losses, police-reported cybercrime and business cyber security data." },
  pspchistory: { contractpatterns: "Follow awards, amendments and repeated vendor relationships. Find patterns worth checking against the original disclosures." },
  crtcradio: { signalrelics: "Explore historical modems, computers, telephones and radio equipment through museum records, dates, makers and image rights." },
  npriprovince: { pollutantledger: "Explore reports from familiar airports, breweries, factories and utilities. Map Canadian pollutant releases and inspect transfers, disposals and greenhouse gas histories." },
  chinmuseums: { museumatlas: "Compare Canadian museum collections by subject across provinces and territories, and find the museum’s own collection links." },
  chinclasses: { museumdrawer: "Open a local cabinet of historic specimens and modern biodiversity records around Langley, Edmonton, Winnipeg, Toronto, Montréal and Halifax." },
  federalturnout: { voterecord: "See how your MP voted in Canada’s House of Commons. Pick a riding or member, search a bill or issue and open the official roll call." },
  npideactivations: { doctorcompass: "Choose a province or territory to find the official route to primary care. Check a physician separately with the regulator that covers the practice." },
  crossrefjournals: { researchledger: "Browse Canadian research by topic or university. Follow shared awards and related papers, check for corrections and open copies, or search Crossref by title, author or DOI." },
  oonivolume: { ispreportcard: "Compare seven Canadian internet networks, then explore the most common CCTS internet complaints by provider, province and year." },
  echowater: { pollutantledger: "Explore reports from familiar airports, breweries, factories and utilities. Map Canadian pollutant releases and inspect transfers, disposals and greenhouse gas histories." },
  cfpbnorthwest: { obsiledger: "Compare Canadian bank complaints by firm and year. Follow a number back to the report or find a published case like yours." },
  ausworkforce: { doctorcompass: "Looking for care in Canada? Find the official primary care service and physician register for your province or territory." },
  ausmedicare: { doctorcompass: "Choose a province or territory to find the official route to primary care. Check a physician separately with the regulator that covers the practice." },
  englandae: { waitatlas: "Look up published surgery waits, explore Québec waiting lists and browse historical Ontario queues. Nine provinces have records, with different dates and measures." },
  usrecallcamp: { recallradar: "Compare Canadian recall and safety notices over the same months in three years. Explore the Salmonella spike or check a vehicle or child car seat." },
  usmodelrecalls: { maplegarage: "Which cars were built in Canada? Browse assembly towns and decades, compare documented vehicles and open the museum or factory record behind each one." },
  asrsintake: { strangeskies: "Search aviation occurrence reports by location, year and event. Try the 200-foot wildlife strike rule and explore bird strike counts." },
  asrssamples: { strangeskies: "Search aviation occurrence reports by location, year and event. Try the 200-foot wildlife strike rule and explore bird strike counts." },
  uswaterfreight: { harbournow: "Find ships observed in Halifax and Vancouver, compare passenger ferry traffic by local hour, and check published cruise calls." },
  tristates: { pollutantledger: "Explore reports from familiar airports, breweries, factories and utilities. Map Canadian pollutant releases and inspect transfers, disposals and greenhouse gas histories." },
  canmethanol: { pollutantledger: "Explore reports from familiar airports, breweries, factories and utilities. Map Canadian pollutant releases and inspect transfers, disposals and greenhouse gas histories." },
  asicshorts: { marketshadows: "Read CIRO short-sale summaries, signed trading corrections and short positions in your browser." },
  ausliquidations: { insolvencyatlas: "Explore insolvency counts and rates, or compare filings with grocery prices and policy rates." },
  acmatv: { "cancon-atlas": "Explore Canadian music by decade, language or artist. Compare CRTC decisions and playing times for recordings with the same title." },
  acsborder: { "census-lens": "Compare housing costs across vintages." },
  dcgrowth: { "census-lens": "Check data availability before comparing national population figures with Canadian census profiles." },
  clarkair: { "airpair": "Compare stations by location and period." },
  landsatscenes: { radarscenes: "Compare the dates of optical and radar observations over Canadian places." },
  usunemployment: { metroeconomy: "Compare labour-market changes with Canadian cities." },
  industrialpower: { gridpulse: "See electricity demand and market prices in Canada and Europe." },
  workshareus: { "metroeconomy": "Compare labour-market participation with Canadian employment series." },
  residentialpower: { "gridpulse": "Compare state retail price changes with periods of changing generation." },
  usanominalgdp: { "metroeconomy": "Read US national output alongside Canadian regional indicators." },
  cornstates: { "prairiegrain": "Compare harvest patterns with Canadian grain records." },
  drugrecallreports: { "recallradar": "Compare annual reports with Canadian recall notices." },
  gazetteerplaces: { "census-lens": "Find country-level gazetteer coverage for place-based tools." },
  wpplifespan: { "census-lens": "Compare demographic indicators by country and year." },
  beaconparticles: { "airpair": "Explore the Vancouver and Seattle air monitoring records." },
  dolfields: { "metroeconomy": "Track schema changes before reusing the tables in a labour statistics tool." },
  canexportshares: { "exportneighbours": "Compare Canada’s destination shares with the partner countries in Export Neighbours." },
  nzdecades: { ephemeraatlas: "Explore the dates and holding institutions of individual catalogue items." },
  anneeditions: { bookgraveyard: "Read a Canadian classic and follow its dated edition record." },
  jmasakura: { weatherarchive: "Compare Canadian station weather, explore Christmas or a birthday across decades, and check the weather after Shubenacadie Sam’s predictions." },
  capedams: { radarscenes: "See how much of Theewaterskloof’s mapped footprint was water in this month.", riverpulse: "Follow Canadian river gauges, compare seasonal water levels and discharge, and retain dated source receipts." },
  brazilpix: { paperchequetrail: "Rank Canadian federal programs by monthly cheque count, value or share and compare two payment histories." },
  medicare: { doctorcompass: "Find the official route to primary care in a Canadian province or territory." },
  nhsrtt: { waitatlas: "Explore published Canadian surgery waits and the coverage of each provincial series." },
  openpayments: { researchgrants: "Trace public research funding in Canada by project or university." },
  oshainspections: { inspectiontrail: "Explore a different inspection system through dated Canadian food inspection records." },
  fcastats: { fraudpulse: "Explore Canadian fraud reports and the losses recorded in them." },
  farareports: { lobbytrail: "Look up Canadian lobbying disclosures under federal and Toronto rules." },
  uspatents: { patentattic: "Look up historical Canadian patent grants and stamped patent numbers." },
  useggs: { yesterdaysgroceries: "Price a grocery basket in Canada over time." },
  usgas: { fxreceipt: "Convert a US dollar price into Canadian dollars." },
  usstarts: { "housing-pulse": "Explore Canadian housing construction and rents." },
  uswomen: { wagewindow: "Compare Canadian wages across occupations and regions." },
  uscoffee: { yesterdaysgroceries: "Compare grocery prices in Canada over time." },
  uspower: { gridpulse: "See how Canadian provinces generate electricity." },
  ushours: { wagewindow: "Look up Canadian pay by occupation." },
  usemployed: { wagewindow: "Explore pay by job and region in Canada." },
  factory: { importtrail: "Explore what Canada buys from US producers and other trading partners." },
  usjobs: { wagewindow: "Switch to Canada and compare pay by occupation and region." },
  loonie: { bankrates: "Check daily Canadian dollar rates against the US dollar and euro." },
  yieldgap: { bankrates: "Explore Canadian rates alongside this US comparison." },
  boc: {
    bankrates: "Switch from monthly averages to daily exchange rates.",
    bankfamily: "Check the legal institution behind a Canadian banking brand.",
    fxreceipt: "Reconstruct a foreign purchase and compare card charges.",
  },
  lakeice: {
    iceweeks: "Compare East Coast sea ice by winter week.",
    lakeprofiles: "Explore oxygen measurements in Halifax lakes.",
  },
  phones: {
    prefixdiary:
      "Look up the area and exchange behind a Canadian phone prefix.",
    "ccts-ledger": "Explore Canadian telephone service complaints.",
  },
  broadband: {
    telecompulse: "Compare internet use, fixed broadband and mobile subscriptions across countries.",
    broadbandatlas: "Check local coverage in Canada.",
    internetbills: "Compare your bill with Canadian price studies.",
  },
  internet: {
    telecompulse: "Compare internet use, fixed broadband and mobile subscriptions across countries.",
    slowweb: "Race the same file on dial-up, DSL and fibre.",
    broadbandatlas: "Zoom in on reported Canadian broadband coverage.",
    internetbills: "Compare your bill with Canadian price studies.",
  },
  lifecsv: {
    "census-lens": "See how the share of older residents varies across Canada.",
  },
  worldpop: { "census-lens": "Compare populations in Canadian communities." },
  poweraccess: { gridpulse: "Explore electricity supply in Canada." },
  euenergy: { gridpulse: "Explore the Canadian generation mix." },
  usfood: { yesterdaysgroceries: "Price a historical Canadian grocery basket." },
  usdebt: { bankrates: "Explore Canadian interest rates." },
  treasuryrates: { bankrates: "Explore Canadian interest rates." },
  inflation: { yesterdaysgroceries: "Trace individual Canadian food prices." },
  realgrowth: { metroeconomy: "Explore the economies of Canadian cities." },
  urban: { "census-lens": "Look up a Canadian community." },
  infantmortality: { "census-lens": "Explore the age breakdown in Canada." },
  waterstress: { riverpulse: "Follow Canadian river measurements." },
  mapanchors: { halifaxtimelens: "Explore the history of Halifax." },
  usfailures: { bankfamily: "Explore the institutions behind Canadian bank brands." },
  hotdays: { weatherarchive: "Compare these estimates with Canadian station observations." },
  usagencies: { researchgrants: "Explore individual Canadian research grants.", contractpatterns: "Follow Canadian contract disclosures." },
  leavinghome: { "housing-pulse": "Explore housing and rents in Canada.", movebench: "Compare the costs of a move." },
  onlinesales: { internetbills: "Explore the cost of getting online in Canada." },
  bankdoors: { bankfamily: "See which Canadian brands share a bank." },
  ukcomplaints: { obsiledger: "Explore Canadian ombudsman cases under a different reporting system." },
  firecost: { firefootprints: "Explore Canadian fire perimeters by year." },
  areacodes: { prefixdiary: "Look up a Canadian area code and telephone exchange." },
  netnumbers: { "asn-canada": "Explore individual Canadian networks and their address ranges." },
  routegrowth: { backbonecompare: "Compare two networks and their connections.", "asn-canada": "Explore Canadian network registrations." },
  transitmodes: { transitreceipt: "See observations from Canadian transit vehicles." },
  seattleroutes: { transitreceipt: "Explore vehicle observations in Canada." },
  releasecalendar: { packagepulse: "Compare npm releases and dependencies.", dependencyxray: "Inspect a dependency lockfile." },
  uscomplaints: {
    obsiledger: "Explore Canadian bank complaints. OBSI uses different reporting rules.",
  },
  renew: {
    gridpulse: "Break down the Canadian electricity mix by region and source.",
    gridreceipt: "Compare Ontario hourly demand with its forecast.",
  },
  eia: {
    gridpulse: "Break down the Canadian electricity mix by region and source.",
    gridreceipt: "Compare Ontario hourly demand with its forecast.",
  },
  temp: {
    sciencearcade: "Try a simplified warming model and change the response time.",
    weatherarchive: "Explore individual Canadian weather stations by date.",
    winterroadcalendar:
      "See how long northern winter roads stayed open each season.",
  },
  ustemp: {
    weatherarchive: "Explore individual Canadian weather stations by date.",
    winterroadcalendar:
      "See how long northern winter roads stayed open each season.",
  },
  usrain: {
    riverpulse: "Follow seasonal water levels at Canadian river gauges.",
    stormtracks: "Replay Atlantic storms and compare coastal water levels.",
  },
  co2: {
    sciencearcade: "Hold CO₂ steady after a jump and watch the temperature respond.",
    pollutantledger:
      "Switch from atmospheric concentration to releases reported by Canadian facilities.",
    airpair: "Compare local air quality readings with model estimates.",
  },
  sun: {
    auroratrace: "Replay a magnetic storm at opposite ends of Canada.",
    sunledger: "Compare solar energy by month in Canadian cities.",
  },
  halifax: {
    halifaxnext: "Check departures at the ferry terminal.",
    ferrycountss: "Explore Halifax ferry boardings by hour and direction.",
    harbournow:
      "See when passenger ferries were observed moving around Halifax Harbour.",
    transitreceipt:
      "Compare Halifax bus predictions with later vehicle sightings and saved alerts.",
  },
  move: {
    "census-lens":
      "Compare the places people moved between in the 2021 Census.",
    movebench: "Try a move using two rents, job offers and moving costs.",
  },
  mobile: {
    telecompulse:
      "Compare internet use, fixed broadband and mobile subscriptions across countries.",
    "ccts-ledger": "See what customers reported about wireless service.",
  },
  fertility: {
    namewaves: "Follow the rise and fall of a baby name.",
    carecompass:
      "Explore Canadian child care directories and reported capacity.",
  },
  air: {
    terminalpulse: "Break Canadian passenger traffic down by airport.",
    sameflight: "Read complaint outcomes for passengers on the same flight.",
  },
  forest: {
    firefootprints: "Explore Canadian wildfire perimeters across years.",
    canopycensus: "Zoom in to individual trees in Canadian cities.",
  },
  rail: {
    railcrossings:
      "Find Canadian crossings and compare reported train traffic.",
    occurrenceatlas: "Read the records behind Canadian rail incidents.",
  },
  visitors: {
    parkvisits: "Which Canadian parks and historic sites draw the most visits?",
    tripbrief: "Explore Canadian travel advisories by destination.",
  },
  cal: {
    transitreceipt:
      "Switch from Calgary ridership to individual bus visits in Halifax and Langley.",
    highwayframe: "Explore Calgary road cameras.",
  },
  cstation: {
    transitreceipt:
      "Switch from Calgary ridership to individual bus visits in Halifax and Langley.",
    highwayframe: "Explore Calgary road cameras.",
  },
  gb: {
    collisionledger: "Compare Canadian collision rates per distance travelled.",
    bikecounts: "Switch to individual bicycle counters in Canadian cities.",
  },
  gblocal: {
    collisionledger: "Compare Canadian collision rates per distance travelled.",
    bikecounts: "Switch to individual bicycle counters in Canadian cities.",
  },
  seattle: {
    bookgraveyard: "Read a passage from a Canadian classic.",
    libraryworkbench: "Explore what Canadian libraries lend and offer.",
  },
  sown: {
    prairiegrain: "Follow crops from Prairie shipping points.",
    exportneighbours: "Explore the countries buying Canadian crops.",
  },
  honey: {
    importtrail: "Look up honey imports and the countries they come from.",
    prairiegrain: "Explore another harvest by crop and shipping point.",
  },
  maple: {
    exportneighbours: "Find the countries that buy Canadian maple syrup.",
    yesterdaysgroceries:
      "Build a grocery basket at historical Canadian prices.",
  },
  ns: {
    halifaxtimelens: "See how Halifax changed during these decades.",
    "census-lens": "Compare Nova Scotia households in the 2021 Census.",
  },
  nsbirth: {
    namewaves: "Find the years when a first name peaked.",
    "census-lens": "Explore the age distribution in Nova Scotia communities.",
  },
  drivein: {
    screenplaces: "Find places where films were shot in Canada.",
    screenradar: "Explore Canadian films and actors by birthplace.",
  },
  movies: {
    screenplaces: "Find places where films were shot in Canada.",
    screenradar: "Explore Canadian films and actors by birthplace.",
  },
  eclipse: {
    eclipseatlas: "Replay an eclipse from your own location.",
    skygeometry: "Explore the sky above a Canadian city.",
    nightfinder: "See how the Moon changes the hours of darkness.",
  },
  music: {
    formatshift:
      "Follow one album from vinyl to tape, disc and digital editions.",
    charttimemachine: "Find a number one single on Canada’s RPM charts.",
    canadian78s: "Listen to recordings from the shellac era.",
  },
  tapes: {
    formatshift:
      "Follow one album from vinyl to tape, disc and digital editions.",
    charttimemachine: "Find a number one single on Canada’s RPM charts.",
    canadian78s: "Listen to recordings from the shellac era.",
  },
  radio: {
    atlanticdial: "Tune in to an Atlantic Canadian station.",
    "cancon-atlas": "Explore Canadian music and broadcast decisions.",
    crtcfile: "Follow a broadcast application through the CRTC.",
  },
  sam: {
    weatherarchive:
      "Check Sam’s calls against the next 42 days of local weather.",
    rinkweather: "Explore a Montréal winter through daily skating conditions.",
  },
  tv: {
    crtcfile: "Read applications, interventions and broadcasting decisions.",
    screenradar: "Browse TV shows and Canadian films.",
  },
};
const airports = {
  Abbotsford: "annual-Abbotsford, British Columbia",
  Calgary: "annual-Calgary International, Alberta",
  Edmonton: "annual-Edmonton International, Alberta",
  Halifax: "annual-Halifax/Robert L Stanfield International, Nova Scotia",
  Hamilton: "annual-Hamilton, Ontario",
  Kelowna: "annual-Kelowna, British Columbia",
  Montréal: "annual-Montréal/Pierre Elliott Trudeau International, Quebec",
  Ottawa: "annual-Ottawa/Macdonald-Cartier International, Ontario",
  Québec: "annual-Québec/Jean Lesage International, Quebec",
  Regina: "annual-Regina International, Saskatchewan",
  Saskatoon: "annual-Saskatoon/John G Diefenbaker International, Saskatchewan",
  "St. John's": "annual-St John's International, Newfoundland and Labrador",
  "Toronto - Billy Bishop": "annual-Toronto/Billy Bishop Toronto City, Ontario",
  "Toronto - Pearson": "annual-Toronto/Lester B Pearson International, Ontario",
  Vancouver: "annual-Vancouver International, British Columbia",
  Victoria: "annual-Victoria International, British Columbia",
  Winnipeg:
    "annual-Winnipeg/James Armstrong Richardson International, Manitoba",
};
const provinces = {
  "Newfoundland and Labrador": "2021A000210",
  "Prince Edward Island": "2021A000211",
  "Nova Scotia": "2021A000212",
  "New Brunswick": "2021A000213",
  Quebec: "2021A000224",
  Ontario: "2021A000235",
  Manitoba: "2021A000246",
  Saskatchewan: "2021A000247",
  Alberta: "2021A000248",
  "British Columbia": "2021A000259",
  Yukon: "2021A000260",
  "Northwest Territories": "2021A000261",
  Nunavut: "2021A000262",
  Canada: "2021A000011124",
  Québec: "2021A000224",
};
const municipalities = [
  "1003",
  "1006",
  "1012",
  "1022",
  "1028",
  "1039",
  "1040",
  "1043",
  "15001",
  "15002",
  "15004",
  "15007",
  "15011",
  "15015",
  "15022",
  "15025",
  "15029",
  "15034",
  "15036",
  "15038",
  "15039",
  "15043",
  "15046",
  "15051",
  "15055",
  "15062",
  "15065",
  "15070",
  "15075",
  "17005",
  "17010",
  "17015",
  "17021",
  "17030",
  "17034",
  "17040",
  "17041",
  "17042",
  "17044",
  "17047",
  "17049",
  "17052",
  "19008",
  "19012",
  "19016",
  "19021",
  "21007",
  "21008",
  "21018",
  "21023",
  "23008",
  "23019",
  "23025",
  "24025",
  "24029",
  "24030",
  "24034",
  "24039",
  "26005",
  "26010",
  "26014",
  "27008",
  "27806",
  "29005",
  "29011",
  "29803",
  "3004",
  "3011",
  "3015",
  "3019",
  "3023",
  "3027",
  "3032",
  "3045",
  "3050",
  "31006",
  "31012",
  "31020",
  "31026",
  "33006",
  "33015",
  "33019",
  "33024",
  "33028",
  "33035",
  "33042",
  "33045",
  "33054",
  "33067",
  "33074",
  "35010",
  "35016",
  "35018",
  "35029",
  "37005",
  "37010",
  "37014",
  "37024",
  "37028",
  "37033",
  "39007",
  "39019",
  "39032",
  "39045",
  "41005",
  "41009",
  "41013",
  "41025",
  "43008",
  "43012",
  "43017",
  "43023",
  "47007",
  "47012",
  "47023",
  "47026",
  "47030",
  "49005",
  "49011",
  "49022",
  "49024",
  "49032",
  "5005",
  "5009",
  "5014",
  "5018",
  "5023",
  "5032",
  "5037",
  "5042",
  "51007",
  "51009",
  "51013",
  "51022",
  "51032",
  "51034",
  "51038",
  "51043",
  "53007",
  "53012",
  "53023",
  "53033",
  "55003",
  "55005",
  "55010",
  "55014",
  "55025",
  "55030",
  "55034",
  "59007",
  "7005",
  "7009",
  "7014",
  "7024",
  "7035",
  "7041",
  "9009",
  "9020",
  "9027",
  "9032",
  "9052",
  "9056",
];
export const visitMeasures = {
  webeditions: "Requests",
  webdomains: "Outside domains",
  webcookies: "Cookies",
};
guides.webdomains = guides.webcookies = guides.webeditions;

function geography(k, id) {
  if (!id) return;
  if (k === "ns" || k === "nsbirth") return provinces["Nova Scotia"];
  if (k === "bcmun") {
    if (id === "0") return provinces["British Columbia"];
    if (municipalities.includes(id)) return "2021A000559" + id.padStart(5, "0");
    return;
  }
  return provinces[id.replace(/-(in|out)$/, "")];
}

const glowPlaces = {
  CAN007008: "halifax",
  CAN002014: "langley",
  CAN013001: "whitehorse",
  CAN009046: "toronto",
  CAN007003: "sydney",
  CAN011078: "montreal",
  CAN001016: "fort-mcmurray",
  CAN002013: "abbotsford",
  CAN002003: "victoria",
  CAN002007: "kelowna",
  CAN001006: "calgary",
  CAN001011: "edmonton",
  CAN003011: "winnipeg",
  CAN009031: "ottawa",
  CAN011085: "quebec",
  CAN005001: "st-johns",
};
export function glowPlace(id) {
  return glowPlaces[id] || "";
}

// Explicit product equivalents only. A historical pound of bread and a modern
// 675 g loaf are different packages. Do not transfer an out-of-range date.
const groceryProducts = new Map([
  ["bread", ["v1353834326", "white bread, 675 g"]],
  ["butter", ["v1353834287", "butter, 454 g"]],
  ["eggs", ["v1353834290", "eggs, 1 dozen"]],
  ["flour", ["v1353834329", "wheat flour, 2.5 kg"]],
  ["sugar", ["v1353834330", "white sugar, 2 kg"]],
]);
function retailPath(product) {
  return "/priceatlas/?" + new URLSearchParams({product, areas:"CA,BC,ON,NS"}) + "#explore";
}

// Today's retail series is a different dataset. Never count this as an archive
// match or pass through a historical date, location, or arbitrary search text.
export function retailSearch(term) {
  const query = String(term ?? "").toLowerCase().trim().replace(/\s+/g, " ");
  const food = query.replace(/^(?:prices?|cost) of /, "").replace(/ (?:prices?|cost)$/, "");
  const item = /^(?:milk|(?:1 ?(?:l|litre|liter)|1000 ?ml) milk|milk (?:1 ?(?:l|litre|liter)|1000 ?ml))$/.test(food)
    ? ["v1353834283", "milk, 1 L"]
    : groceryProducts.get(food === "egg" ? "eggs" : food);
  return item && {label:"Compare recent Canadian prices for " + item[1] + " in Price Atlas →", path:retailPath(item[0])};
}

// Reviewed two-bedroom asking rent markets in Housing Pulse. Keep this
// keyed by stable source row ID. A former series or a metro subdivision
// with no direct equivalent should open the general comparison.
const rentMarkets = {
  carents: {
    r10: "Halifax", r67: "Barrie", r70: "Brantford",
    r146: "Calgary", r33: "Drummondville", r148: "Edmonton",
    r18: "Fredericton", r121: "Greater Sudbury", r81: "Guelph",
    r85: "Hamilton", r168: "Kamloops", r169: "Kelowna",
    r90: "Kingston", r153: "Lethbridge", r96: "London",
    r20: "Moncton", r46: "Montréal", r172: "Nanaimo",
    r104: "Oshawa", r110: "Peterborough", r48: "Québec",
    r156: "Red Deer", r140: "Regina", r22: "Saint John",
    r141: "Saskatoon", r56: "Sherbrooke", r6: "St. John's",
    r122: "Thunder Bay", r125: "Toronto", r184: "Vancouver",
    r186: "Victoria", r128: "Windsor", r134: "Winnipeg",
    r162: "Chilliwack",
  },
  cavacancy: {
    v5: "Halifax", v32: "Barrie", v33: "Brantford",
    v2: "Calgary", v4: "Edmonton", v22: "Greater Sudbury",
    v34: "Guelph", v6: "Hamilton", v35: "Kelowna",
    v31: "Kingston", v8: "London", v36: "Moncton",
    v11: "Oshawa", v37: "Peterborough", v15: "Québec",
    v16: "Regina", v18: "Saint John", v20: "Saskatoon",
    v21: "Sherbrooke", v19: "St. John's", v23: "Thunder Bay",
    v24: "Toronto", v26: "Vancouver", v27: "Victoria",
    v28: "Windsor", v29: "Winnipeg", v10: "Montréal",
  },
};

export function destinations(k, id, other = "", period = "") {
  const guide = { ...guides[k] };
  const item = k === "grocer" && groceryProducts.get(id);
  const area = k === "localcpi" && /^CA-(BC|AB|SK|MB|ON|QC|NB|NS|PE|NL)$/.test(id) && id.slice(3);
  if (item || area) guide.priceatlas = "See recent Statistics Canada retail prices in a separate table. Dates, units and methods can differ.";
  if (k === "bcmun" && [id, other].some((i) => ["15001", "15002"].includes(i)))
    guide.langleychanges =
      "Follow development applications and Township permits around Langley.";
  return Object.entries(guide).map(([tool, description]) => {
    let path = "/" + tool + "/";
    const year = period.slice(0, 4);
    const month = /^\d{4}-(?:0[1-9]|1[0-2])$/.test(period) ? period : "";
    if (k === "iqaluiteggs" && tool === "priceatlas")
      path += "nunavut-food-price-survey/2013-to-2018/?a=Iqaluit&b=Nunavut&item=eggs-large#history";
    if (k === "borderstandards" && tool === "borderpulse")
      path += "?" + new URLSearchParams({ view: "standards",
        port: id === "pacific" ? "pacific-highway" : "douglas-peace-arch", ...(month && { month }) });
    if (k === "ssctarget" && tool === "servicepromise")
      path += "incidents/#" + new URLSearchParams({ metric: "ssc", ...(month && { month }), period: "monthly" });
    if (k === "bcclosures" && tool === "roadpulse")
      path += "?" + new URLSearchParams({ view: "history", ...(month && { year }),
        road: "route:Highway 3", kind: "closed", season: "11" }) + "#hh-season";
    if (k === "albertaprograms" && tool === "carecompass") {
      path += "alberta-history/";
      if (month && /-(01|04|07|10)$/.test(month))
        path += "?month=" + year + "-" + String(+month.slice(5) + 2).padStart(2, "0");
    }
    if (k === "petlicences" && tool === "petnamewaves")
      path += "#" + new URLSearchParams({ name: id.split("|")[1] || "", year });
    if (k === "parkcounts" && tool === "parkvisits")
      path +=
        "?" +
        new URLSearchParams({
          first: id,
          ...(other ? { second: other } : {}),
          ...(year ? { year: year + "-" + String(+year + 1).slice(-2) } : {}),
        }) +
        "#explore";
    if (k === "fees" && tool === "tuitiontrail") {
      const [field, left] = id.split("|");
      const right =
        other?.split("|")[1] ||
        (left === "Canada" ? "British Columbia" : "Canada");
      path +=
        "?" +
        new URLSearchParams({
          field,
          left,
          right,
          ...(year ? { year: year + "/" + (+year + 1) } : {}),
        }) +
        "#fees";
    }
    const query = (values) => "?" + new URLSearchParams(values);
    let handoff;
    if (tool === suppliers[k])
      handoff = {
        iqaluiteggs: "Check the survey cells in Price Atlas →",
        borderstandards: "Compare the same month in Border Pulse →",
        ssctarget: "Check the fiscal year in Service Promise →",
        bcclosures: "Read November reports in Road Pulse →",
        albertaprograms: "Find programs in Care Compass →",
      }[k];
    if (tool === "housing-pulse" && k === "cahousing" && /^h11-[2356]$/.test(id)) {
      path += query({province:"British Columbia"}) + "#annual";
      handoff = "Compare BC housing and earnings over time →";
    }
    if (tool === "wagewindow" && k === "cawages" && ["v2108935", "v2108932"].includes(id)) {
      path += query({cpi:"Nova Scotia", from:"2000-01", to:"2025-01"}) + "#raise-form";
      handoff = "Compare purchasing power with Nova Scotia inflation →";
    }
    if (tool === "terminalpulse" && k === "nsboardings") {
      path += query({ airport: airports.Halifax });
      handoff = "Explore annual Halifax traffic in Terminal Pulse →";
    }
    if (tool === "housing-pulse" && (k === "carents" || k === "cavacancy")) {
      const cities = rentMarkets[k];
      if (Object.hasOwn(cities, id)) {
        const market = cities[id] + ", Census metropolitan area (CMA)";
        path += query({measure:"Average asking rent", unit:"Apartment - 2 bedrooms", market}) + "#content";
        handoff = "See recent two-bedroom asking rents in " + cities[id] + " →";
        description = "Two-bedroom asking rents in " + cities[id] + " from a separate quarterly survey. The measure and dates differ.";
      }
    }
    if (tool === "priceatlas" && item) {
      path = retailPath(item[0]);
      handoff = "Compare recent Canadian prices for " + item[1] + " →";
    }
    if (tool === "priceatlas" && area) {
      path += "?" + new URLSearchParams({areas:"CA," + area, yearArea:area}) + "#year-changes";
      handoff = "See recent grocery price changes in " + area + " →";
    }
    if (k === "honey" && tool === "importtrail") {
      path += "records/hs-040900/" + (year === "2023" ? "2023/" : "");
      handoff = "See Canadian honey importers" + (year === "2023" ? " in 2023" : " in the latest edition") + " →";
    }
    if (k === "grocer" && tool === "yesterdaysgroceries")
      path += "#" + new URLSearchParams({ s: "urban", p: year, q: id + ".1" });
    if (tool === "sciencearcade" && k === "papertitles" && id === "quantum") path += "quantum-computer/";
    if (tool === "sciencearcade" && k !== "papertitles" && k !== "solarradio") {
      if (k === "perimeter") {
        path += id === "papers" ? "error-correction/" : id === "postdocs" ? "canada/" : "quantum-computer/";
      } else if (k === "ozone") {
        path += "absorption/";
        description = "Change the ozone column, then see how a Canadian instrument measures ozone using ultraviolet light.";
      } else if (k === "planets" && id === "transit") {
        path += "transit/#v=1.95,0,0";
        description = "Try the size of 55 Cancri e measured with Canada’s MOST telescope. Drag the planet across its star.";
      } else if (k === "planets" && id === "microlensing") {
        path += "lens/";
        description = "Try bending light, then see real arcs in the Canada–France–Hawaii Telescope gallery. The arcs illustrate lensing on a larger scale.";
      } else if (k === "planets" && id === "radial-velocity") {
        path += "orbit/";
        description = "Change an orbit and compare its shape with Canada’s Alouette 1 satellite.";
      } else if (k === "planets") {
        path += "transit/";
        description = "Compare with a different view of a planet crossing its star.";
      } else {
        path += "warming/";
      }
    }
    if (tool === "eclipseatlas" && /^\d{4}/.test(period))
      path += "#year=" + period.slice(0, 4);
    if (tool === "slowweb") path += "#transfer";
    if (k === "christmassnow" && tool === "weatherarchive") {
      const [station, m] = id.split(":");
      path +=
        "christmas/?" +
        new URLSearchParams({
          station,
          year: period.slice(0, 4),
          metric:
            [
              "SNOW_ON_GROUND",
              "TOTAL_SNOW",
              "MIN_TEMPERATURE",
              "MAX_TEMPERATURE",
            ][+m] || "SNOW_ON_GROUND",
        });
    }
    if (tool === "cityglow" && /^CAN\d+$/.test(id)) {
      const city = glowPlace(id) || "langley";
      path +=
        "#" +
        new URLSearchParams({
          city,
          a: id,
          b: id === "CAN007008" ? "CAN002014" : "CAN007008",
          year: period.slice(0, 4),
        });
    }
    if (tool === "clockchanges" && id.includes("|")) {
      const [zone, m] = id.split("|"),
        y = Number(period.slice(0, 4));
      path +=
        "#" +
        new URLSearchParams({
          zone,
          ...(y ? { at: Date.UTC(y, +m - 1, 1, 12) / 1000 } : {}),
        });
    }
    if (
      tool === "census-lens" &&
      ["pop", "move", "bcmun", "ns", "nsbirth"].includes(k)
    ) {
      const left = geography(k, id),
        peer = geography(k, other);
      if (left) {
        const right =
          peer && peer !== left
            ? peer
            : k === "bcmun" && left !== provinces["British Columbia"]
              ? provinces["British Columbia"]
              : left === provinces.Canada
                ? provinces["British Columbia"]
                : provinces.Canada;
        path += query({ left, right });
        description =
          peer && peer === right
            ? "Compare both selected places in the 2021 Census. Names and boundaries can differ."
            : "Open the 2021 Census profile and compare ages, households and housing.";
      } else if (k === "bcmun")
        description =
          "Choose a community in Census Lens. This area has no direct profile match.";
    }
    if (tool === "govtrackercensus" && period)
      path += "#" + new URLSearchParams({ visit: period, id });
    if (tool === "bankrates" && k === "thaidebt") {
      path += "#thailand";
    } else if (tool === "bankrates" && k !== "yieldgap") {
      const series = k === "loonie" ? "FXUSDCAD" : id.replace(/^FXM/, "FX");
      path += query({
        view: "fx",
        series,
        compare: series === "FXUSDCAD" ? "FXEURCAD" : "FXUSDCAD",
      });
    }
    if (tool === "terminalpulse" && k === "checkpointtime") {
      const airport = airports[id.split("|")[0]],
        against = airports[other.split("|")[0]];
      if (airport)
        path += query({
          airport,
          ...(against && against !== airport ? { against } : {}),
        });
      else description = "Explore passenger traffic at Canadian airports.";
    }
    if (tool === "halifaxnext") {
      const start = id[5];
      const terminal = {
        D: "alderney-ferry",
        H: "halifax-ferry-terminal",
        W: "woodside-ferry",
      }[start];
      if (terminal) path += terminal + ".html";
    }
    if (tool === "harbournow") path += "passenger-ferries/halifax/";
    if (tool === "transitreceipt" && k === "halifax")
      path += "?agency=halifax#explorer";
    if (k === "sam" && tool === "weatherarchive") path += "groundhog/";
    if (
      tool === "charttimemachine" &&
      +period.slice(0, 4) >= 1965 &&
      +period.slice(0, 4) <= 1999
    ) {
      const year = period.slice(0, 4);
      path += "?date=" + year + "-07-01";
      description = "Find the Canadian number one around July 1, " + year + ".";
    }
    if (tool === "petitionpulse" && id)
      path += "#" + new URLSearchParams({ id });
    if (tool === "processinghistory" && k === "castudypermits")
      path += "#permit-volume";
    if (tool === "telecompulse" && ["internet", "mobile", "broadband"].includes(k))
      path += "#world";
    if (tool === "researchgrants" && k === "cordisstarts")
      path += "?view=europe&eu=canada";
    if (tool === "lobbytrail" && k === "uslobbyreports")
      path += "us/";
    if (tool === "planehere" && k === "localmovements") {
      const params = new URLSearchParams({ metric: "share" });
      if (/^\d+$/.test(id)) params.set("a", id);
      if (/^\d+$/.test(other)) params.set("b", other);
      if (/^\d{4}-\d{2}$/.test(period)) params.set("month", period);
      path += "airport-traffic/?" + params;
    }
    if (tool === "campcalendar" && k === "campdays") path += "weekends/";
    if (tool === "snowcourses" && k === "fraserpeaks") {
      const params = new URLSearchParams({view:"river", station:id});
      if (/^\d{4}-\d{2}$/.test(period)) params.set("a", period.slice(0,4));
      path += "?" + params;
    }
    if (tool === "harvestcompare" && k === "canolashare") {
      const params = new URLSearchParams({ source: "ca", crop: "16", metric: "production" });
      if (/^\d+$/.test(id)) params.set("a", id);
      if (/^\d+$/.test(other)) params.set("b", other);
      if (/^\d{4}$/.test(year)) params.set("year", year);
      path += "#" + params;
    }
    if (tool === "researchledger" && ["medtitles", "scititles"].includes(k)) {
      const params = new URLSearchParams({ view: "trends" });
      if (/^[a-z0-9-]+$/.test(id)) {
        params.set("index", k === "medtitles" ? "PubMed" : "SciX");
        params.set("topic", id);
        if (/^[a-z0-9-]+$/.test(other)) params.set("other", other);
        if (/^\d{4}$/.test(year)) params.set("year", year);
      }
      path += "?" + params;
    }
    if (tool === "routearchaeologist" && k === "routetables") {
      const params = new URLSearchParams({ view: "collectors", measure: "v6" });
      if (/^[a-z0-9._-]+$/i.test(id)) params.set("a", id);
      if (/^[a-z0-9._-]+$/i.test(other)) params.set("b", other);
      if (/^\d{4}-\d{2}-\d{2}$/.test(period)) params.set("date", period);
      path += "?" + params;
    }
    if (tool === "radarscenes" && k === "capedams") {
      path += "africa/";
      if (/^\d{4}-\d{2}$/.test(period))
        path += "?month=" + Number(period.slice(5)) + "&year=" + period.slice(0, 4) + "#history";
    }
    if (tool === "radarscenes" && k === "radar" && period)
      path +=
        "#" +
        new URLSearchParams({
          a: period === "2022-04-03" ? "2022-05-09" : "2022-04-03",
          b: period,
        });
    if (tool === "licencestreets" && k === "streets" && id)
      path +=
        "#" +
        new URLSearchParams({
          street: id,
          ...(period
            ? {
                a: period.startsWith("1998") ? "2025" : "1998",
                b: period.slice(0, 4),
              }
            : {}),
        });
    if (tool === "mergerdiary" && period)
      path +=
        "#" +
        new URLSearchParams({
          year: period.slice(0, 4),
          outcome: id === "all" ? "" : id,
          closed: "1",
        });
    if (tool === "ix-ledger")
      path +=
        "port-fees/" +
        (k === "ports" ? "?" + new URLSearchParams({ service: id }) : "") +
        "#history";
    if (tool === "bidwindow" && k === "publicjobs") path += "#extensions";
    return {
      title: titles[tool],
      ...(handoff ? { handoff } : {}),
      path,
      description,
      ...(tool === suppliers[k] ? { supplies: true } : {}),
    };
  });
}

// Require a complete tool name so a search for one place stays focused on that place.
export function linkedNames(k) {
  return Object.keys(guides[k] || {}).map((id) => titles[id]);
}
