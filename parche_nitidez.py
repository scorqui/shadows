#!/usr/bin/env python3
"""Parche de nitidez para los portales «Sol y sombra» (SOMBRAS_portal_*_v2_*.html).

Problema: cada portal pinta las sombras en un lienzo de 1000 x 1000 píxeles (un píxel por celda
de 2 m del MDS02) y, al acercarse, solo amplía ese lienzo con una transformación CSS de hasta 12
aumentos. El navegador estira y suaviza la imagen: de cerca, todo se ve desenfocado.

Arreglo: un segundo lienzo, encima del original y debajo de las secciones y edificios, que se
vuelve a pintar a la resolución real de la pantalla con solo la parte visible del mapa. Cada píxel
de la pantalla interpola (bilineal) la altura del MDS02, la superficie de sombra que ya calcula el
portal, las normales, el relieve y la máscara de mar, y decide sol o sombra a esa escala. Las
sombras salen con bordes limpios y el relieve, con su textura, sin la mancha del escalado. No
cambia ni el cálculo del sol ni los datos: es la misma información de 2 m, mejor dibujada.

Uso (una sola vez sobre la carpeta del portal; se puede repetir: sustituye el bloque si ya está):
    python3 parche_nitidez.py /ruta/a/shadows
    python3 parche_nitidez.py SOMBRAS_portal_38006_Arona_2_v2_20261008.html ...

Escribe los ficheros en su sitio. Los que no son portales de sombras (índice, otros HTML) los deja
igual. Sin dependencias: solo la biblioteca estándar de Python 3.
"""
import pathlib
import re
import sys

INICIO = '<!-- nitidez v3: inicio -->'
FIN = '<!-- nitidez v3: fin -->'

BLOQUE = INICIO + r'''
<script>
/* v3 (dic 2026): nitidez al acercar. El lienzo de 1000 x 1000 (una celda de 2 m por píxel) se veía
   desenfocado al ampliarlo. Este lienzo #hd repinta solo la parte visible a la resolución de la
   pantalla, interpolando alturas, superficie de sombra, normales, relieve y mar. Mismo dato de 2 m. */
(function(){
  if(typeof stage === 'undefined' || typeof render !== 'function') return;
  const hd = document.createElement('canvas'); hd.id = 'hd'; hd.setAttribute('aria-hidden', 'true');
  hd.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;display:none';
  stage.insertBefore(hd, $('ov'));
  const hctx = hd.getContext('2d');
  let im = null, raf = 0, tmr = 0;
  const MAXPX = 4.5e6;                                   // tope de píxeles por repintado (móviles con pantalla densa)
  function ahora(){ if(tmr){ clearTimeout(tmr); tmr = 0; } if(!raf) raf = requestAnimationFrame(() => { raf = 0; pinta(); }); }
  function luego(){ if(raf) return; clearTimeout(tmr); tmr = setTimeout(() => { tmr = 0; pinta(); }, 70); }
  function oculta(){ hd.style.display = 'none'; }
  // por celda, una vez por instante: iluminación (normal · sol) y altura de la sombra sobre el suelo.
  // Las dos son lineales, así que interpolarlas por celda da lo mismo que interpolar normales y alturas.
  let LAM = null, DZ = null, clave = '';
  function celdas(sol){
    const n = zone.n, k0 = st.k + '|' + st.m + '|' + st.d + '|' + st.min;
    if(clave === k0 && LAM && LAM.length === n*n) return;
    if(!LAM || LAM.length !== n*n){ LAM = new Float32Array(n*n); DZ = new Float32Array(n*n); }
    const {zi, S, nx, ny, nz} = zone;
    if(sol.alt > 0){
      const sx = Math.sin(sol.az)*Math.cos(sol.alt), sy = Math.cos(sol.az)*Math.cos(sol.alt), sz = Math.sin(sol.alt);
      for(let k=0;k<n*n;k++){ LAM[k] = nx[k]*sx + ny[k]*sy + nz[k]*sz; DZ[k] = S[k] - zi[k]; }
    }
    clave = k0;
  }

  function pinta(){
    if(!zone || !DI){ oculta(); return; }
    const W = wrap.clientWidth, H = wrap.clientHeight, n = zone.n;
    if(!W || !H){ oculta(); return; }
    let dpr = window.devicePixelRatio || 1;
    if(W*H*dpr*dpr > MAXPX) dpr = Math.sqrt(MAXPX/(W*H));
    if(W/n*view.s*dpr <= 1.05){ oculta(); return; }      // sin ampliar, el lienzo original ya basta
    if(playT && W/n*view.s <= 1.05){ oculta(); return; }
    let acc = null, mx = 1, sol = null;
    if(playT) dpr = Math.min(dpr, 1);                     // animando: menos píxeles para que no se frene
    if(st.mode === 'dia'){ acc = zone.hours[st.m + '-' + st.d]; if(!acc){ oculta(); return; } mx = (DI.set - DI.rise)/60; }
    else if(st.mode === 'inst'){ const {ms} = utcOf(st.m, st.d, st.min); sol = sunPos(ms, zone.z.lat, zone.z.lon); celdas(sol); }
    const t0 = performance.now();
    const PW = Math.max(1, Math.round(W*dpr)), PH = Math.max(1, Math.round(H*dpr));
    const x0 = -view.x/view.s, y0 = -view.y/view.s, w = W/view.s, h = H/view.s;   // parte visible, en px del escenario
    if(hd.width !== PW || hd.height !== PH){ hd.width = PW; hd.height = PH; im = null; }
    if(!im) im = hctx.createImageData(PW, PH);
    // celda (fraccionaria) de cada columna y fila de píxeles; los centros de celda están en i + 0,5
    const I0 = new Int32Array(PW), I1 = new Int32Array(PW), FX = new Float32Array(PW);
    const J0 = new Int32Array(PH), J1 = new Int32Array(PH), FY = new Float32Array(PH);
    const cel = q => { let g = q*n/W - 0.5; if(g < 0) g = 0; if(g > n-1) g = n-1; const a = Math.floor(g); return [a, Math.min(a+1, n-1), g - a]; };
    for(let u=0;u<PW;u++){ const [a, b, f] = cel(x0 + (u+0.5)*w/PW); I0[u] = a; I1[u] = b; FX[u] = f; }
    for(let v=0;v<PH;v++){ const [a, b, f] = cel(y0 + (v+0.5)*h/PH); J0[v] = a*n; J1[v] = b*n; FY[v] = f; }
    const D = im.data, P = PAL(), {hs, sea} = zone, dk = dark();
    const night = sol ? sol.alt <= 0 : true;
    let o = 0;
    for(let v=0;v<PH;v++){
      const r0 = J0[v], r1 = J1[v], fy = FY[v], gy = 1 - fy;
      for(let u=0;u<PW;u++, o+=4){
        const a = r0 + I0[u], b = r0 + I1[u], c = r1 + I0[u], d = r1 + I1[u], fx = FX[u], gx = 1 - fx;
        const wa = gx*gy, wb = fx*gy, wc = gx*fy, wd = fx*fy;
        if(sea[a]*wa + sea[b]*wb + sea[c]*wc + sea[d]*wd > 0.5){ D[o]=P.sea[0]; D[o+1]=P.sea[1]; D[o+2]=P.sea[2]; D[o+3]=255; continue; }
        const hh = hs[a]*wa + hs[b]*wb + hs[c]*wc + hs[d]*wd;
        if(st.mode === 'inst'){
          const tex = 0.82 + 0.18*hh;
          let lam = 0, som = night;
          if(!night){
            lam = LAM[a]*wa + LAM[b]*wb + LAM[c]*wc + LAM[d]*wd;
            // altura de la superficie de sombra sobre el suelo, interpolada: sombra si pasa de 25 cm (como el portal)
            som = DZ[a]*wa + DZ[b]*wb + DZ[c]*wc + DZ[d]*wd > 0.25 || lam <= 0;
          }
          if(som){ D[o]=P.sh[0]*tex; D[o+1]=P.sh[1]*tex; D[o+2]=P.sh[2]*tex; }
          else { const f = Math.min(1, lam/0.8); D[o]=(P.low[0]+(P.lit[0]-P.low[0])*f)*tex; D[o+1]=(P.low[1]+(P.lit[1]-P.low[1])*f)*tex; D[o+2]=(P.low[2]+(P.lit[2]-P.low[2])*f)*tex; }
        } else if(st.mode === 'dia'){
          const k = (acc[a]*wa + acc[b]*wb + acc[c]*wc + acc[d]*wd)/6/mx, col = ramp(k), tex = 0.86 + 0.14*hh;
          D[o]=col[0]*tex; D[o+1]=col[1]*tex; D[o+2]=col[2]*tex;
        } else {
          const g = dk ? 30 + 34*hh : 200 + 45*hh; D[o]=g; D[o+1]=g*.98; D[o+2]=g*.94;
        }
        D[o+3] = 255;
      }
    }
    hctx.putImageData(im, 0, 0);
    hd.style.left = x0 + 'px'; hd.style.top = y0 + 'px'; hd.style.width = w + 'px'; hd.style.height = h + 'px';
    hd.style.display = '';
    window.__hdms = Math.round(performance.now() - t0);
  }

  // se engancha a las funciones del portal: cada vez que cambia el dato, repinta enseguida;
  // al mover o ampliar, el lienzo nítido se desplaza con el mapa y se repinta al parar
  const oRender = render, oDia = renderDay, oVista = applyView;
  render = function(){ const r = oRender.apply(this, arguments); clave = ''; if(st.mode !== 'dia') ahora(); else oculta(); return r; };
  renderDay = async function(){ const r = await oDia.apply(this, arguments); ahora(); return r; };
  applyView = function(){ const r = oVista.apply(this, arguments); luego(); return r; };
  ahora();
})();
</script>
''' + FIN

# los portales v2 se reconocen por estas piezas, que el parche necesita
NECESITA = ['id="stage"', 'function render()', 'async function renderDay()', 'function applyView()', 'function sweep(']


def parchea(p: pathlib.Path) -> str:
    s = p.read_text(encoding='utf-8')
    if not all(k in s for k in NECESITA):
        return 'no es un portal de sombras: sin cambios'
    if INICIO in s:
        s2 = re.sub(re.escape(INICIO) + r'.*?' + re.escape(FIN), lambda m: BLOQUE, s, flags=re.S)
        estado = 'actualizado'
    else:
        i = s.rindex('</body>')
        s2 = s[:i] + BLOQUE + '\n' + s[i:]
        estado = 'parcheado'
    if s2 == s:
        return 'ya estaba al día'
    p.write_text(s2, encoding='utf-8')
    return estado


def main(args):
    if not args:
        print(__doc__)
        return 1
    fichs = []
    for a in args:
        q = pathlib.Path(a)
        fichs += sorted(q.glob('SOMBRAS_portal_*.html')) if q.is_dir() else [q]
    cuenta = {}
    for f in fichs:
        e = parchea(f)
        cuenta[e] = cuenta.get(e, 0) + 1
        print(f'{f.name}: {e}')
    print('—', ', '.join(f'{v} {k}' for k, v in cuenta.items()))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
