// snowflakes.js — enables Snowfall-Gyro (https://github.com/havaianasdestruido/Snowfall-Gyro)
// during winter for the visitor's hemisphere, and always during the
// Christmas weeks (20-31 December).
//
// The hemisphere is guessed from the visitor's IANA time zone, so no
// geolocation permission prompt is needed. Unknown zones default to the
// northern hemisphere.

const SNOWFALL_URL =
  "https://cdn.jsdelivr.net/gh/havaianasdestruido/Snowfall-Gyro@main/snowfall.js";

// Time zones south of the equator (prefix match). Winter there runs
// June-August instead of December-February.
const SOUTHERN_TIME_ZONES = [
  "America/Sao_Paulo", "America/Argentina", "America/Santiago",
  "America/Asuncion", "America/Montevideo", "America/La_Paz",
  "America/Lima", "America/Bogota", "America/Guayaquil",
  "America/Campo_Grande", "America/Cuiaba", "America/Porto_Velho",
  "America/Rio_Branco", "America/Manaus", "America/Boa_Vista",
  "America/Recife", "America/Fortaleza", "America/Bahia",
  "America/Belem", "America/Maceio", "America/Araguaina",
  "Africa/Johannesburg", "Africa/Windhoek", "Africa/Maputo",
  "Africa/Harare", "Africa/Lusaka", "Africa/Luanda",
  "Africa/Gaborone", "Africa/Maseru", "Africa/Mbabane",
  "Australia/", "Pacific/Auckland", "Pacific/Chatham",
  "Pacific/Fiji", "Pacific/Port_Moresby", "Antarctica/",
  "Indian/Antananarivo", "Indian/Mauritius", "Indian/Reunion",
];

function isSouthernHemisphere() {
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    return SOUTHERN_TIME_ZONES.some((prefix) => zone.startsWith(prefix));
  } catch (error) {
    return false;
  }
}

function snowSeason(now) {
  const month = now.getMonth() + 1; // 1-12
  const day = now.getDate();

  // Christmas weeks: 20-31 December, everywhere.
  if (month === 12 && day >= 20) {
    return true;
  }

  // Winter: Dec-Feb in the north, Jun-Aug in the south.
  if (isSouthernHemisphere()) {
    return month >= 6 && month <= 8;
  }
  return month === 12 || month <= 2;
}

if (
  snowSeason(new Date()) &&
  !window.matchMedia("(prefers-reduced-motion: reduce)").matches
) {
  import(SNOWFALL_URL)
    .then((module) => {
      const Snowfall = module.default;
      // Snow settles on the fieldset boxes only. The header is not a
      // target: on mobile it spans the whole width at the top, so it
      // would catch every flake and leave no snow under the title.
      // Tables are never targets either, and the fork ignores the main
      // layout table by default.
      const targets = document.querySelectorAll("fieldset");
      new Snowfall([...targets]);
    })
    .catch(() => {
      // No snow is better than a broken page.
    });
}
