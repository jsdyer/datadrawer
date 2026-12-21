// Slugs refer to web/stories.json. Ask readers to find the values in the
// current chart so the tour never supplies a second copy of the data.
const tours = [
  {
    id: "halifax",
    title: "A day in Halifax",
    description: "Cross the harbour, catch a flight and see the city after dark.",
    stops: [
      ["ferry", "Start on the Dartmouth side. In 2019, did more people board for Halifax in July or August?", ["2019-07", "2019-08"]],
      ["stanfield-boardings", "Now try the airport. Was July or August busier for departing passengers in 2019?", ["2019-07", "2019-08"]],
      ["extra-bedroom", "Go apartment hunting in 2025. Was the rent gap for a second bedroom twice as large in Vancouver as in Halifax?", ["2025-01"]],
      ["halifax-glow", "Look down on Halifax at night. Pin 2016 and move to 2023. How much brighter did the area look on average?", ["2016-01", "2023-01"]],
    ],
  },
  {
    id: "sky",
    title: "Past the Moon",
    description: "Compare two bright Moons, then hunt for planets around distant stars.",
    stops: [
      ["moon-width", "Try “Near and bright” and “Far and bright” below the chart. How much wider does the nearer Moon look?"],
      ["sunspots", "Watch the Sun quiet down. Pin the 1957 peak and slide seven years ahead. What happened to the sunspot number?", ["1957-01", "1964-01"]],
      ["planet-total", "Look beyond our solar system. Which year stands out between 2014 and 2018? Keep its planet count in mind.", ["2014-01", "2015-01", "2016-01", "2017-01", "2018-01"]],
      ["planet-transits", "Of the planets discovered in 2016, how many gave themselves away by dimming their star?", ["2016-01"]],
    ],
  },
  {
    id: "web",
    title: "From dial-up to today",
    description: "Put a modern page on a dial-up modem and race a web crawler.",
    stops: [
      ["online", "Set the year to 2000. Which side of the Canada–US border had already passed 50% internet use?", ["2000-01"]],
      ["dial-up", "Choose 53.2 kbps dial-up. Compare the first and latest dates. How long would you wait for the middle desktop page each time?"],
      ["mobile-weight", "Try 1.5 Mbps DSL on the latest mobile sample. Can the light page arrive in under a minute? What about the heavy one?"],
      ["read-the-web", "Pick 2023. At one page a second, could you finish an average crawl in a century? Try 1,000 per second.", ["2023-01"]],
    ],
  },
  {
    id: "breakfast",
    title: "The breakfast table",
    description: "Shop for eggs and toast in 1920, then follow two Canadian harvests.",
    stops: [
      ["eggs-price", "Imagine paying for a dozen eggs with a dollar in 1920. How much change would you have left at the average city price?", ["1920-01"]],
      ["bread-price", "Take a quarter to the bakery. Would it buy four pounds of bread in 1920? How about in 1933?", ["1920-01", "1933-01"]],
      ["honey", "Something sweet for the toast. Pin 2023 and move to 2024. Did Canadian beekeepers report more honey or less?", ["2023-01", "2024-01"]],
      ["maple", "Switch to maple syrup. Did the 2024 harvest double the 2023 total, or fall just short?", ["2023-01", "2024-01"]],
    ],
  },
  {
    id: "showtime",
    title: "Friday night rewind",
    description: "Flip through records, put on a playlist and head to the drive-in.",
    stops: [
      ["vinyl", "Start in the record shop. How close did Canadian vinyl album sales come to a million dollars in 2000?", ["2000-01"]],
      ["music", "Skip ahead to 2017, the first year showing both formats. Did streaming already bring in more money than CDs?", ["2017-01"]],
      ["drive-ins", "Find the 2003 season. Did Canada report more or fewer drive-ins the following year?", ["2003-01", "2004-01"]],
      ["cinema", "Pin 2018 and jump to 2024. Had paid cinema admissions made it back to their pre-pandemic level?", ["2018-01", "2024-01"]],
    ],
  },
  {
    id: "spring",
    title: "Chasing spring",
    description: "Look for spring in Ontario ice, Nova Scotia frog calls and Tokyo blossoms.",
    stops: [
      ["ontario-ice-off", "Start in 2012. Was the median report of ice disappearing more than a month before May 1?", ["2012-01"]],
      ["spring-peepers", "Listen for frogs in Nova Scotia. How many days before May 1 did the middle calling report fall in 2012?", ["2012-01"]],
      ["nova-scotia-dandelions", "Stay in Nova Scotia. Was the median first bloom report in 2012 more than two weeks ahead of May 1?", ["2012-01"]],
      ["tokyo-cherry-blossom-days", "Finish in Tokyo. In which spring did the first blossoms reach full bloom in just three days, 1964 or 1966?", ["1964-01", "1966-01"]],
    ],
  },
];

export function availableTours(cards) {
  const slugs = new Set(cards.map(card => card.slug));
  return tours.map(({ id, title, description, stops }) => ({
    id, title, description,
    stops: stops.filter(([slug]) => slugs.has(slug)).map(([slug, prompt, dates = []]) => ({ slug, prompt, dates })),
  })).filter(tour => tour.stops.length >= 2);
}
