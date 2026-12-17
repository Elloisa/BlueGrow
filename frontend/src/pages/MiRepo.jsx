// Mi repo: el semestre del colaborador de un vistazo (semanas, racha, XP y competencias).
import { useEffect, useState } from "react";
import { llamar } from "../api.js";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

function etiquetaSemana(semanaActual, indice, total) {
  // semanaActual es el lunes (AAAA-MM-DD) de la última celda
  const [a, m, d] = semanaActual.split("-").map(Number);
  const fecha = new Date(Date.UTC(a, m - 1, d - 7 * (total - 1 - indice)));
  return `Semana del ${fecha.getUTCDate()} de ${MESES[fecha.getUTCMonth()]}`;
}

export default function MiRepo({ token, perfil, irA }) {
  const [juego, setJuego] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("/api/juego", token).then(setJuego).catch((e) => setError(e.message));
  }, [token]);

  if (!juego) return error ? <p role="alert">{error}</p> : <p>Cargando tu repo…</p>;

  const total = juego.celdas.length;
  const sinCommitEstaSemana = juego.celdas[total - 1] === 0;
  const nivelXp = 500;

  return (
    <section>
      <p className="cmd">$ git log --author="{perfil.nombre.split(" ")[0].toLowerCase()}"</p>
      <h2>Mi repo</h2>

      <div className="indicadores">
        <div><strong className="cifra">{juego.commits}</strong> commits</div>
        <div><strong className="cifra">{juego.evidencias}</strong> evidencias</div>
        <div><strong className="cifra">{juego.racha}</strong> semanas de racha</div>
        <div><strong className="cifra">{juego.xp}</strong> XP</div>
      </div>

      {sinCommitEstaSemana && (
        <p className="nota" role="status">
          Aún no registras esta semana.{" "}
          <button onClick={() => irA("commit")}>Hacer commit</button>
        </p>
      )}

      <h3>Tu semestre <small className="aviso">26 semanas · la última es la actual</small></h3>
      <div className="sem" role="img" aria-label={`${juego.commits} semanas con commit de ${total}`}>
        {juego.celdas.map((nivel, i) => {
          const vacaciones = juego.vacaciones.includes(i);
          const clases = `l${nivel}${i === total - 1 ? " ahora" : ""}${vacaciones ? " vac" : ""}`;
          const detalle = vacaciones ? "vacaciones" : nivel ? `${nivel} evidencia(s)` : "sin registro";
          return <i key={i} className={clases} title={`${etiquetaSemana(juego.semana_actual, i, total)}: ${detalle}`} />;
        })}
      </div>
      <p className="aviso">Más oscuro = más evidencias. Rayado = vacaciones: no rompen la racha.</p>

      <h3>Competencias <small className="aviso">3 evidencias completan una</small></h3>
      {juego.competencias.length === 0 ? (
        <p className="aviso">Aparecerán cuando registres tu primera semana.</p>
      ) : (
        <div className="comp">
          {juego.competencias.map((c) => (
            <div key={c.codigo} className={c.completa ? "completa" : ""}>
              {c.nombre}
              <small>{c.completa ? `completa · ${c.evidencias}` : `${c.evidencias} de 3`}</small>
            </div>
          ))}
        </div>
      )}

      <h3>Siguiente nivel de hábito</h3>
      <div className="barra" aria-hidden="true"><i style={{ width: `${Math.min(100, (juego.xp % nivelXp) / 5)}%` }} /></div>
      <p className="aviso">{juego.xp % nivelXp} de {nivelXp} XP. Los puntos son solo tuyos: no entran a la evaluación de desempeño.</p>

      {juego.squad.personas > 1 && (
        <p className="nota">
          Meta del equipo: {juego.squad.con_commit} de {juego.squad.personas} personas hicieron commit esta
          semana (meta: {juego.squad.meta}). No hay ranking individual.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
