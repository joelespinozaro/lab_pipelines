"""Genera las 10 facturas ficticias de document_samples/ (datos inventados)."""
import sys
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib import colors

OUT = sys.argv[1] if len(sys.argv) > 1 else "document_samples"

INVOICES = [
    # nro, fecha, proveedor, ruc, contacto, email, tel, cliente_empresa, items, pago
    ("INV-2024-001", "2024-03-14", "ACME SUPPLIES S.A.C.", "20512345671", "Juan Pérez",
     "juan.perez@ejemplo.com", "+51 987 654 321", "Global Retail Perú S.A.",
     [("Servicio de hosting", 12, 120.00), ("Licencia software", 3, 310.00), ("Soporte técnico", 1, 450.00)],
     "Transferencia bancaria"),
    ("INV-2024-002", "2024-03-18", "CREATIVA STUDIO E.I.R.L.", "20601234562", "María Torres",
     "maria.torres@ejemplo.com", "+51 912 345 678", "Bright Media Agency S.A.C.",
     [("Diseño de identidad visual", 1, 2800.00), ("Piezas para redes sociales", 20, 45.00), ("Sesión fotográfica", 2, 600.00)],
     "Tarjeta 4111 1111 1111 1111"),
    ("INV-2024-003", "2024-04-02", "CLOUDHOST PERÚ S.A.C.", "20555123453", "Carlos Ramírez",
     "carlos.ramirez@ejemplo.com", "+51 998 112 233", "Startup Ventures S.A.C.",
     [("Servidor virtual 4 vCPU", 3, 180.00), ("Backup gestionado", 3, 45.00), ("Certificado SSL", 1, 89.00)],
     "Transferencia bancaria"),
    ("INV-2024-004", "2024-04-10", "ENERGÍA VERDE CONSULTORES S.A.C.", "20488776654", "Lucía Fernández",
     "lucia.fernandez@ejemplo.com", "+51 955 443 210", "Manufacturas Andinas S.A.",
     [("Auditoría energética", 1, 4200.00), ("Informe de eficiencia", 1, 1500.00), ("Capacitación al personal", 4, 350.00)],
     "Transferencia bancaria"),
    ("INV-2024-005", "2024-04-22", "LEGALEDGE ABOGADOS S.CIVIL R.L.", "20511223345", "Andrés Salazar",
     "andres.salazar@ejemplo.com", "+51 977 665 544", "Inmobiliaria Pinnacle S.A.C.",
     [("Revisión de contratos", 6, 450.00), ("Due diligence inmobiliaria", 1, 2500.00)],
     "Cheque"),
    ("INV-2024-006", "2024-05-06", "DATADRIVEN ANALYTICS S.A.C.", "20609988776", "Valeria Quispe",
     "valeria.quispe@ejemplo.com", "+51 944 321 987", "RetailMax Perú S.A.",
     [("Dashboard de ventas", 1, 3800.00), ("Modelo de pronóstico", 1, 4500.00), ("Horas de consultoría", 10, 120.00)],
     "Tarjeta 5555 5555 5555 4444"),
    ("INV-2024-007", "2024-05-20", "CONSTRUYE BIEN S.A.C.", "20477889907", "Jorge Mendoza",
     "jorge.mendoza@ejemplo.com", "+51 966 778 899", "Horizonte Propiedades S.A.C.",
     [("Remodelación de oficina", 1, 18500.00), ("Instalación eléctrica", 1, 4200.00), ("Pintura y acabados", 1, 3100.00)],
     "Transferencia bancaria"),
    ("INV-2024-008", "2024-06-03", "MARKETING DIGITAL PRO S.A.C.", "20605544338", "Daniela Rojas",
     "daniela.rojas@ejemplo.com", "+51 933 221 100", "Cafetería Aroma Andino E.I.R.L.",
     [("Gestión de campañas", 3, 900.00), ("Pauta en buscadores", 1, 1500.00), ("Reporte mensual", 3, 150.00)],
     "Transferencia bancaria"),
    ("INV-2024-009", "2024-06-17", "LOGÍSTICA RÁPIDA S.A.C.", "20533445569", "Miguel Castillo",
     "miguel.castillo@ejemplo.com", "+51 922 334 455", "Textiles del Sur S.A.",
     [("Transporte Lima - Arequipa", 4, 850.00), ("Almacenaje (pallet/mes)", 12, 65.00), ("Seguro de carga", 1, 320.00)],
     "Tarjeta 4111 1111 1111 1111"),
    ("INV-2024-010", "2024-07-01", "SEGURIDAD TOTAL S.A.C.", "20488112230", "Patricia Vargas",
     "patricia.vargas@ejemplo.com", "+51 911 223 344", "Colegio Nuevo Horizonte S.A.C.",
     [("Servicio de vigilancia", 1, 6400.00), ("Cámaras IP instaladas", 8, 280.00), ("Mantenimiento de alarmas", 1, 450.00)],
     "Transferencia bancaria"),
]


def money(x):
    return f"{x:,.2f}"


def draw(inv):
    nro, fecha, prov, ruc, contacto, email, tel, cliente, items, pago = inv
    c = canvas.Canvas(f"{OUT}/{nro}.pdf", pagesize=A4)
    c.setTitle(f"Factura {nro}")
    W, H = A4
    L, R = 20 * mm, W - 20 * mm
    y = H - 25 * mm

    c.setFont("Helvetica-Bold", 16)
    c.drawString(L, y, prov)
    c.setFont("Helvetica", 9.5)
    c.drawString(L, y - 14, f"RUC: {ruc}   ·   Av. Ejemplo 123, Lima, Perú")

    c.setFont("Helvetica-Bold", 20)
    c.drawRightString(R, y, "FACTURA")

    y -= 45
    c.setFont("Helvetica", 10.5)
    rows = [("Factura N°:", nro), ("Fecha:", fecha), ("Proveedor:", prov), ("Cliente:", cliente)]
    for k, v in rows:
        c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, k)
        c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, v)
        y -= 15

    y -= 6
    c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, "Contacto:")
    c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, contacto)
    y -= 15
    c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, "Email:")
    c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, email)
    y -= 15
    c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, "Tel:")
    c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, tel)

    # Tabla de ítems: columnas anchas para que ningún monto se parta en dos líneas
    y -= 30
    cols = [L, L + 82 * mm, L + 108 * mm, L + 140 * mm]  # inicio de cada columna
    head = ["Descripción", "Cant.", "P. Unit.", "Total"]
    c.setFillColor(colors.HexColor("#E8EDF4"))
    c.rect(L, y - 5, R - L, 18, stroke=0, fill=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(cols[0] + 3, y, head[0])
    c.drawRightString(cols[2] - 6, y, head[1])
    c.drawRightString(cols[3] - 6, y, head[2])
    c.drawRightString(R - 3, y, head[3])
    c.setFont("Helvetica", 10.5)
    subtotal = 0.0
    for desc, qty, pu in items:
        y -= 20
        tot = qty * pu
        subtotal += tot
        c.drawString(cols[0] + 3, y, desc)
        c.drawRightString(cols[2] - 6, y, str(qty))
        c.drawRightString(cols[3] - 6, y, money(pu))
        c.drawRightString(R - 3, y, money(tot))
        c.setStrokeColor(colors.HexColor("#D5DBE4")); c.line(L, y - 6, R, y - 6)

    igv = round(subtotal * 0.18, 2)
    total = subtotal + igv
    y -= 30
    for k, v, bold in [("Subtotal:", subtotal, False), ("IGV (18%):", igv, False), ("Total:", total, True)]:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 10.5)
        c.drawRightString(cols[3] - 6, y, k)
        c.drawRightString(R - 3, y, f"S/ {money(v)}")
        y -= 16

    y -= 20
    c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, "Medio de pago:")
    c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, pago)
    y -= 15
    c.setFont("Helvetica-Bold", 10.5); c.drawString(L, y, "Condiciones:")
    c.setFont("Helvetica", 10.5); c.drawString(L + 31 * mm, y, "Pago a 30 días")

    c.setFont("Helvetica-Oblique", 8.5)
    c.setFillColor(colors.HexColor("#6E7F9C"))
    c.drawString(L, 15 * mm, "Documento ficticio generado para el laboratorio AI Solution Architect. Datos inventados.")
    c.save()
    return subtotal, igv, total


for inv in INVOICES:
    s, i, t = draw(inv)
    print(inv[0], f"subtotal={s:.2f} igv={i:.2f} total={t:.2f}")
