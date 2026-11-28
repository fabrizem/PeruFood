import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api.js";

const PORCIONES = [0.5, 1, 1.5, 2];
const META_KCAL = 2000; // referencia general; no es una recomendación personalizada
const fmt = (x) => Math.round(x).toLocaleString("es-PE");

function Macros({ n }) {
  const p = n.proteinas_g * 4, c = n.carbohidratos_g * 4, g = n.grasas_g * 9, t = p + c + g || 1;
  return (
    <div>
      <div className="macrobar" role="img" aria-label="Reparto de calorías por macronutriente">
        <span style={{ width: `${(c / t) * 100}%` }} className="m-c" />
        <span style={{ width: `${(p / t) * 100}%` }} className="m-p" />
        <span style={{ width: `${(g / t) * 100}%` }} className="m-g" />
      </div>
      <ul className="macrolist">
        <li><i className="m-c" />Carbohidratos <b>{fmt(n.carbohidratos_g)} g</b></li>
        <li><i className="m-p" />Proteínas <b>{fmt(n.proteinas_g)} g</b></li>
        <li><i className="m-g" />Grasas <b>{fmt(n.grasas_g)} g</b></li>
        <li><i className="m-s" />Sodio <b>{fmt(n.sodio_mg)} mg</b></li>
      </ul>
    </div>
  );
}

function Analizar({ dishes, onAdded }) {
  const [file, setFile] = useState(null), [preview, setPreview] = useState(null);
  const [res, setRes] = useState(null), [sel, setSel] = useState(null), [factor, setFactor] = useState(1);
  const [busy, setBusy] = useState(false), [err, setErr] = useState(""), [added, setAdded] = useState(false);
  const bySlug = useMemo(() => Object.fromEntries(dishes.map((d) => [d.slug, d])), [dishes]);
  const galeria = useRef(), camara = useRef();

  async function elegir(f) {
    if (!f) return;
    setFile(f); setPreview(URL.createObjectURL(f)); setRes(null); setSel(null); setErr(""); setAdded(false); setFactor(1); setBusy(true);
    try { const r = await api.analyze(f); setRes(r); setSel(r.plato ? r.plato.slug : null); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  async function cambiar(slug) {
    setSel(slug); setAdded(false);
    if (res) api.correct(res.analysis_id, slug).catch(() => {}); // RF-09: se guarda la corrección
  }
  async function agregar() {
    await api.addMeal(sel, factor, res.analysis_id); setAdded(true); onAdded();
  }
  const dish = sel ? bySlug[sel] : null;
  const n = dish && Object.fromEntries(Object.entries(dish.nutricion).map(([k, v]) => [k, v * factor]));

  return (
    <div className="split">
      <section>
        <div className={"drop" + (preview ? " has" : "")} onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => { e.preventDefault(); elegir(e.dataTransfer.files[0]); }}>
          {preview ? <img src={preview} alt="Tu plato" /> : (
            <div><h2>Sube la foto de tu plato</h2><p>Funciona con los 40 platos del catálogo. Una foto completa, con buena luz, da mejores resultados.</p></div>)}
          {busy && <div className="busy" role="status">Analizando tu plato…</div>}
        </div>
        <div className="row">
          <button className="btn" onClick={() => galeria.current.click()}>Elegir foto</button>
          <button className="btn ghost" onClick={() => camara.current.click()}>Tomar foto</button>
        </div>
        <input ref={galeria} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => elegir(e.target.files[0])} />
        <input ref={camara} type="file" accept="image/*" capture="environment" hidden onChange={(e) => elegir(e.target.files[0])} />
        {err && <p className="err" role="alert">{err}</p>}
      </section>

      <section aria-live="polite">
        {!res && !busy && <p className="muted pad">Aquí verás el plato reconocido, sus calorías y nutrientes por porción.</p>}
        {res && (
          <div className="card">
            <p className={"msg " + res.nivel}>{res.mensaje}</p>
            <div className="chips" role="group" aria-label="Posibles platos">
              {res.top3.map((c) => (
                <button key={c.slug} className={"chip" + (sel === c.slug ? " on" : "")} onClick={() => cambiar(c.slug)}>
                  {c.nombre} <b>{Math.round(c.confianza * 100)}%</b>
                </button>))}
            </div>
            {res.nivel === "baja" && (
              <label className="pick">¿Cuál es tu plato?
                <select value={sel || ""} onChange={(e) => e.target.value && cambiar(e.target.value)}>
                  <option value="">Elegir del catálogo…</option>
                  {dishes.map((d) => <option key={d.slug} value={d.slug}>{d.nombre}</option>)}
                </select></label>)}
            {dish && (<>
              <h2 className="dname">{dish.nombre}</h2>
              <p className="muted">{dish.descripcion}</p>
              <div className="portion"><span>Porción</span>
                {PORCIONES.map((p) => <button key={p} className={"seg" + (factor === p ? " on" : "")} onClick={() => { setFactor(p); setAdded(false); }}>{p === 1 ? "Estándar" : `×${p}`}</button>)}
              </div>
              <p className="muted small">{dish.porcion_desc}{factor !== 1 && ` · ×${factor}`}</p>
              <div className="kcal"><b>{fmt(n.kcal)}</b> kcal</div>
              <Macros n={n} />
              <button className="btn wide" onClick={agregar} disabled={added}>{added ? "Agregado a tu día" : "Agregar a mi día"}</button>
              {!dish.verificado && <p className="small muted">Valores estimados, aún sin verificar con tablas oficiales.</p>}
            </>)}
          </div>)}
      </section>
    </div>
  );
}

function Hoy({ data, onDel }) {
  const t = data?.total, pct = t ? Math.min(100, (t.kcal / META_KCAL) * 100) : 0;
  if (!data || !data.entradas.length) return <p className="muted pad">Todavía no agregaste platos hoy. Analiza una foto y toca “Agregar a mi día”.</p>;
  return (
    <div className="narrow">
      <div className="card">
        <div className="kcal"><b>{fmt(t.kcal)}</b> kcal hoy</div>
        <div className="goal" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin="0" aria-valuemax="100"><span style={{ width: pct + "%" }} /></div>
        <p className="small muted">Referencia general de {fmt(META_KCAL)} kcal al día. Tus necesidades pueden ser distintas.</p>
        <Macros n={t} />
      </div>
      <ul className="list">
        {data.entradas.map((e) => (
          <li key={e.id}><span><b>{e.nombre}</b> <small>{e.factor === 1 ? "porción estándar" : `×${e.factor}`}</small></span>
            <span>{fmt(e.nutricion.kcal)} kcal <button className="x" onClick={() => onDel(e.id)} aria-label={`Quitar ${e.nombre}`}>Quitar</button></span></li>))}
      </ul>
    </div>
  );
}

function Catalogo({ dishes }) {
  const [q, setQ] = useState("");
  const f = dishes.filter((d) => (d.nombre + d.categoria).toLowerCase().includes(q.toLowerCase()));
  return (
    <div>
      <input className="search" placeholder="Buscar plato (ej. lomo, sopa)" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar plato" />
      <ul className="grid">
        {f.map((d) => (
          <li key={d.slug} className="dcard"><h3>{d.nombre}</h3><p className="small muted">{d.categoria}</p><p>{d.descripcion}</p>
            <p className="small"><b>{fmt(d.nutricion.kcal)} kcal</b> · {d.porcion_desc}</p></li>))}
      </ul>
      {!f.length && <p className="muted pad">No hay platos con “{q}”.</p>}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("analizar"), [dishes, setDishes] = useState([]), [day, setDay] = useState(null), [err, setErr] = useState("");
  const load = () => api.meals().then(setDay).catch(() => {});
  useEffect(() => { api.dishes().then(setDishes).catch(() => setErr("No se pudo conectar con el servidor. ¿Está encendido el backend (puerto 8000)?")); load(); }, []);
  const tabs = [["analizar", "Analizar"], ["hoy", `Mi día${day?.entradas.length ? ` (${fmt(day.total.kcal)} kcal)` : ""}`], ["catalogo", "Catálogo"]];
  return (
    <>
      <header className="top"><div className="brand">PeruFood</div>
        <nav aria-label="Secciones">{tabs.map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)} aria-current={tab === k ? "page" : undefined}>{l}</button>)}</nav></header>
      <main>
        {err && <p className="err" role="alert">{err}</p>}
        {tab === "analizar" && <Analizar dishes={dishes} onAdded={load} />}
        {tab === "hoy" && <Hoy data={day} onDel={(id) => api.delMeal(id).then(setDay)} />}
        {tab === "catalogo" && <Catalogo dishes={dishes} />}
      </main>
      <footer>Las calorías y nutrientes son aproximados, por porción estándar. No sustituyen la guía de un nutricionista.</footer>
    </>
  );
}
