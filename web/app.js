const displayNames = {
  Germany: "Alemania",
  Netherlands: "Países Bajos",
  Japan: "Japón",
  "Côte d'Ivoire": "Costa de Marfil",
  Sweden: "Suecia",
  Tunisia: "Túnez",
  Spain: "España",
  Belgium: "Bélgica",
  Egypt: "Egipto",
  "Saudi Arabia": "Arabia Saudita",
  "IR Iran": "Irán",
  "New Zealand": "Nueva Zelanda",
};

const DAYS_VISIBLE = 7;
const state = {
  startDate: startOfLocalDay(new Date()),
  dayIndex: 0,
  cache: new Map(),
};

const matchesElement = document.querySelector("#matches");
const dotsElement = document.querySelector("#dots");
const updatedElement = document.querySelector("#updated");
const titleElement = document.querySelector("#day-title");
const kickerElement = document.querySelector("#day-kicker");
const previousButton = document.querySelector("#prev");
const nextButton = document.querySelector("#next");

function startOfLocalDay(value) {
  return new Date(value.getFullYear(), value.getMonth(), value.getDate());
}

function addDays(value, days) {
  const result = new Date(value);
  result.setDate(result.getDate() + days);
  return result;
}

function dateKey(value) {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function displayName(team) {
  return displayNames[team] || team;
}

function formatPercent(value) {
  return Number(value).toLocaleString("es-CL", {
    maximumFractionDigits: 1,
    minimumFractionDigits: Number(value) % 1 === 0 ? 0 : 1,
  });
}

function scoreFromLabel(label) {
  const match = label.match(/(\d+)\s*-\s*(\d+)/);
  return match ? `${match[1]}–${match[2]}` : label;
}

function flagImage(team, logo) {
  if (!logo) return '<span class="flag-fallback" aria-hidden="true">?</span>';
  return `<img class="flag" src="${logo}" alt="Bandera de ${displayName(team)}" />`;
}

function formatDayTitle(dayIndex) {
  const day = addDays(state.startDate, dayIndex);
  if (dayIndex === 0) return "Hoy";
  if (dayIndex === 1) return "Mañana";
  return new Intl.DateTimeFormat("es-CL", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(day);
}

function renderMatch(match) {
  const notice = match.aggregate_leader
    ? `
      <div class="notice compact-notice">
        <span aria-hidden="true">ⓘ</span>
        <span>
          <strong>“Cualquier otro resultado”</strong> reúne
          <strong>${formatPercent(match.aggregate_leader.probability)}%</strong>
          en conjunto (algún equipo marca 4 goles o más).
        </span>
      </div>`
    : "";

  const alternatives = match.alternatives
    .map(
      (item) => `
        <div class="alternative-row">
          <span>${scoreFromLabel(item.score)}</span>
          <span>${formatPercent(item.probability)}%</span>
        </div>`,
    )
    .join("");

  return `
    <article class="match-card">
      <div class="teams">
        <div class="team">
          ${flagImage(match.home, match.home_logo)}
          <span class="team-name">${displayName(match.home)}</span>
        </div>
        <div class="score">
          ${match.home_score}<span>–</span>${match.away_score}
        </div>
        <div class="team">
          ${flagImage(match.away, match.away_logo)}
          <span class="team-name">${displayName(match.away)}</span>
        </div>
      </div>

      <div class="probability">${formatPercent(match.probability)}% según Polymarket</div>
      <p class="card-caption">Marcador concreto más probable</p>
      ${notice}

      <section class="alternatives">
        <h2>Alternativas</h2>
        ${alternatives}
      </section>

      <a
        class="source-link"
        href="https://polymarket.com/es/event/${match.slug}"
        target="_blank"
        rel="noreferrer"
      >Ver mercado ↗</a>
    </article>
  `;
}

function renderNavigation() {
  previousButton.disabled = state.dayIndex === 0;
  nextButton.disabled = state.dayIndex === DAYS_VISIBLE - 1;
  titleElement.textContent = formatDayTitle(state.dayIndex);
  kickerElement.textContent = `Día ${state.dayIndex + 1} de ${DAYS_VISIBLE}`;
  dotsElement.innerHTML = Array.from(
    { length: DAYS_VISIBLE },
    (_, index) => `
      <button
        class="dot ${index === state.dayIndex ? "active" : ""}"
        data-index="${index}"
        aria-label="Ver día ${index + 1}"
      ></button>`,
  ).join("");
}

async function loadDay(index) {
  state.dayIndex = Math.max(0, Math.min(DAYS_VISIBLE - 1, index));
  renderNavigation();

  const selectedDate = addDays(state.startDate, state.dayIndex);
  const key = dateKey(selectedDate);
  matchesElement.innerHTML = '<div class="loading">Consultando Polymarket…</div>';

  try {
    let payload = state.cache.get(key);
    if (!payload) {
      const response = await fetch(`/api/matches?date=${key}`);
      payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "No se pudieron cargar los partidos.");
      }
      state.cache.set(key, payload);
    }

    if (!payload.matches.length) {
      matchesElement.innerHTML = `
        <div class="empty-state">
          <strong>No hay partidos publicados</strong>
          <span>Polymarket todavía no tiene mercados de resultado exacto para este día.</span>
        </div>`;
    } else {
      matchesElement.innerHTML = payload.matches.map(renderMatch).join("");
    }

    updatedElement.textContent = `Actualizado ${new Date(payload.updated_at).toLocaleTimeString(
      "es-CL",
      { hour: "2-digit", minute: "2-digit" },
    )}`;
  } catch (error) {
    matchesElement.innerHTML = `<div class="error">${error.message}</div>`;
  }
}

previousButton.addEventListener("click", () => loadDay(state.dayIndex - 1));
nextButton.addEventListener("click", () => loadDay(state.dayIndex + 1));
dotsElement.addEventListener("click", (event) => {
  const button = event.target.closest("[data-index]");
  if (button) loadDay(Number(button.dataset.index));
});

document.addEventListener("keydown", (event) => {
  if (event.key === "ArrowLeft") loadDay(state.dayIndex - 1);
  if (event.key === "ArrowRight") loadDay(state.dayIndex + 1);
});

loadDay(0);
setInterval(() => {
  state.cache.clear();
  loadDay(state.dayIndex);
}, 60_000);
