"""Informe de frescura del contenido. Uso:

    python tools/frescura.py            # umbral por defecto: 60 dias
    python tools/frescura.py --dias 30
    python tools/frescura.py --json

No corrige nada ni bloquea nada: dice que hay que volver a mirar. Sale 0 siempre salvo error real;
el que corta la compilacion es tools/validate.py, no este.
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)

import frescura  # noqa: E402


def barra(n, total, ancho=24):
    if not total:
        return " " * ancho
    lleno = int(round(ancho * n / float(total)))
    return "#" * lleno + "." * (ancho - lleno)


def main():
    args = sys.argv[1:]
    dias = frescura.DIAS_VIEJO
    if "--dias" in args:
        dias = int(args[args.index("--dias") + 1])
    r = frescura.report(dias=dias)
    if "--json" in args:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0

    t = r["totales"]
    print("Frescura del contenido — %s (umbral %d dias)" % (r["hoy"], r["umbral_dias"]))
    print("=" * 78)
    print("  %-34s %4d de %d" % ("fechas estimadas vigentes", t["estimadas_vigentes"], t["fechas"]))
    print("  %-34s %4d" % ("verificadas hace >= %d dias" % r["umbral_dias"], t["verificacion_vieja"]))
    print("  %-34s %4d" % ("sin checked_on", t["sin_checked_on"]))
    print("  %-34s %4d" % ("escuelas sin ronda para una via", t["escuelas_con_hueco_de_via"]))
    print("  %-34s %4d" % ("montos en null (tuition/vida)", t["montos_nulos"]))
    print("  %-34s %4d" % ("[pendiente] en micrositios", t["pendientes_en_micrositios"]))

    if r["cobertura"]:
        print("\nHUECOS DE VIA — el motor no puede planear estas escuelas en esa via")
        for c in r["cobertura"]:
            print("  %-18s faltan: %s" % (c["school"], ", ".join(c["faltan"])))

    if r["viejas"]:
        print("\nVERIFICACION VIEJA (las %d mas antiguas)" % min(12, len(r["viejas"])))
        for f in r["viejas"][:12]:
            print("  %-18s %-26s %s  %4d dias  %s" % (
                f["school"], f["path"], f["date"], f["edad_dias"], f["source"] or "?"))

    if r["estimadas"]:
        print("\nFECHAS ESTIMADAS VIGENTES (%d) — se reemplazan cuando la escuela publique" % len(r["estimadas"]))
        for f in r["estimadas"][:20]:
            print("  %-18s %-26s %s" % (f["school"], f["path"], f["date"]))
        if len(r["estimadas"]) > 20:
            print("  ... y %d mas" % (len(r["estimadas"]) - 20))

    if r["montos_nulos"]:
        print("\nMONTOS SIN CIFRA")
        for m in r["montos_nulos"]:
            print("  %-18s %s" % (m["school"], m["campo"]))

    print("\nMICROSITIOS")
    print("  %-16s %10s %5s %9s %7s %8s" % ("escuela", "verificado", "dias", "[pend.]", "huecos", "fuentes"))
    for s in sorted(r["micrositios"], key=lambda x: -(x["pendientes"])):
        print("  %-16s %10s %5s %9d %7d %8d" % (
            s["school_id"], s["checked_on"] or "—", s["edad_dias"] if s["edad_dias"] is not None else "—",
            s["pendientes"], s["imagenes_por_llenar"], s["fuentes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
