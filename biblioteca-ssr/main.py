import math
import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

import psycopg2
from psycopg2 import errors
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv("DATABASE_URL")

app = FastAPI(title="Biblioteca Digital SSR")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@contextmanager
def get_db():
    if not DATABASE_URL:
        raise RuntimeError("La variable de entorno DATABASE_URL no está configurada.")
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    try:
        with conn.cursor() as cur:
            yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def redirect_with_msg(path: str, msg: Optional[str] = None, err: Optional[str] = None) -> RedirectResponse:
    params = {}
    if msg:
        params["msg"] = msg
    if err:
        params["err"] = err
    url = f"{path}?{urlencode(params)}" if params else path
    return RedirectResponse(url=url, status_code=303)


def registrar_bitacora(
    cur,
    libro_id: Optional[int],
    libro_titulo: str,
    tipo_movimiento: str,
    cantidad: int,
    stock_total_antes: int,
    stock_total_despues: int,
    stock_disponible_antes: int,
    stock_disponible_despues: int,
    responsable: str = "Bibliotecario",
    motivo: Optional[str] = None,
):
    cur.execute(
        """
        INSERT INTO bitacora_movimientos (
            libro_id, libro_titulo, tipo_movimiento, cantidad,
            stock_total_antes, stock_total_despues,
            stock_disponible_antes, stock_disponible_despues,
            responsable, motivo
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            libro_id,
            libro_titulo,
            tipo_movimiento,
            cantidad,
            stock_total_antes,
            stock_total_despues,
            stock_disponible_antes,
            stock_disponible_despues,
            responsable.strip() or "Bibliotecario",
            (motivo.strip() or None) if motivo else None,
        ),
    )


# ==========================================
# DASHBOARD PRINCIPAL (SSR)
# ==========================================

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, msg: Optional[str] = None, err: Optional[str] = None):
    with get_db() as (_, cur):
        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM libros) AS total_titulos,
                (SELECT COALESCE(SUM(stock_total), 0) FROM libros) AS total_ejemplares,
                (SELECT COALESCE(SUM(stock_disponible), 0) FROM libros) AS ejemplares_disponibles,
                (SELECT COUNT(*) FROM usuarios WHERE activo = TRUE) AS usuarios_activos,
                (SELECT COUNT(*) FROM prestamos WHERE estado = 'Activo') AS prestamos_activos,
                (SELECT COUNT(*) FROM prestamos WHERE estado = 'Activo' AND fecha_limite < CURRENT_DATE) AS prestamos_atrasados,
                (SELECT COUNT(*) FROM bitacora_movimientos) AS total_movimientos
        """)
        stats = cur.fetchone()

        cur.execute("""
            SELECT p.id, l.titulo, u.nombre_completo, u.matricula,
                   p.fecha_prestamo, p.fecha_limite, p.fecha_devolucion,
                   CASE
                       WHEN p.estado = 'Activo' AND p.fecha_limite < CURRENT_DATE THEN 'Atrasado'
                       ELSE p.estado
                   END AS estado_real
            FROM prestamos p
            JOIN libros l ON l.id = p.libro_id
            JOIN usuarios u ON u.id = p.usuario_id
            ORDER BY p.id DESC
            LIMIT 6
        """)
        recientes = cur.fetchall()

        cur.execute("""
            SELECT b.id, b.libro_titulo, b.tipo_movimiento, b.cantidad,
                   b.stock_disponible_antes, b.stock_disponible_despues,
                   b.responsable,
                   TO_CHAR(b.fecha_hora AT TIME ZONE 'America/Mexico_City', 'DD/MM/YYYY HH24:MI') AS fecha_formato
            FROM bitacora_movimientos b
            ORDER BY b.id DESC
            LIMIT 6
        """)
        ultimos_movimientos = cur.fetchall()

        cur.execute("""
            SELECT id, isbn, titulo, autor, stock_disponible, stock_total
            FROM libros
            WHERE stock_disponible <= 1
            ORDER BY stock_disponible ASC, titulo ASC
            LIMIT 5
        """)
        bajo_stock = cur.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_page": "inicio",
            "stats": stats,
            "recientes": recientes,
            "ultimos_movimientos": ultimos_movimientos,
            "bajo_stock": bajo_stock,
            "msg": msg,
            "err": err,
        },
    )


# ==========================================
# MÓDULO DE LIBROS (CRUD + PAGINACIÓN SSR)
# ==========================================

@app.get("/libros", response_class=HTMLResponse)
def listar_libros(
    request: Request,
    q: str = "",
    categoria: str = "",
    page: int = 1,
    msg: Optional[str] = None,
    err: Optional[str] = None,
):
    q_clean = q.strip()
    cat_clean = categoria.strip()
    per_page = 15
    page = max(1, page)

    with get_db() as (_, cur):
        where_sql = " WHERE 1=1"
        params = []

        if q_clean:
            where_sql += " AND (titulo ILIKE %s OR autor ILIKE %s OR isbn ILIKE %s)"
            like = f"%{q_clean}%"
            params.extend([like, like, like])

        if cat_clean:
            where_sql += " AND categoria = %s"
            params.append(cat_clean)

        cur.execute(f"SELECT COUNT(*) AS total FROM libros{where_sql}", params)
        total_resultados = cur.fetchone()["total"]
        total_pages = max(1, math.ceil(total_resultados / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        cur.execute(
            f"SELECT * FROM libros{where_sql} ORDER BY id DESC LIMIT %s OFFSET %s",
            params + [per_page, offset],
        )
        libros = cur.fetchall()

        cur.execute("SELECT DISTINCT categoria FROM libros ORDER BY categoria ASC")
        categorias = [row["categoria"] for row in cur.fetchall()]

    return templates.TemplateResponse(
        request=request,
        name="libros.html",
        context={
            "active_page": "libros",
            "libros": libros,
            "categorias": categorias,
            "q": q_clean,
            "categoria_actual": cat_clean,
            "page": page,
            "total_pages": total_pages,
            "total_resultados": total_resultados,
            "msg": msg,
            "err": err,
        },
    )


@app.post("/libros/crear")
def crear_libro(
    isbn: str = Form(...),
    titulo: str = Form(...),
    autor: str = Form(...),
    categoria: str = Form(...),
    anio_publicacion: int = Form(...),
    stock_total: int = Form(...),
    origen_ingreso: str = Form("Alta Inicial"),
    responsable: str = Form("Bibliotecario"),
):
    if stock_total < 1:
        return redirect_with_msg("/libros", err="El stock inicial debe ser al menos 1.")
    if not (1450 <= anio_publicacion <= 2030):
        return redirect_with_msg("/libros", err="El año de publicación debe estar entre 1450 y 2030.")

    tipo_valido = origen_ingreso if origen_ingreso in ("Alta Inicial", "Compra", "Donación") else "Alta Inicial"

    try:
        with get_db() as (_, cur):
            cur.execute(
                """
                INSERT INTO libros (isbn, titulo, autor, categoria, anio_publicacion, stock_total, stock_disponible)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, titulo
                """,
                (
                    isbn.strip(),
                    titulo.strip(),
                    autor.strip(),
                    categoria.strip(),
                    anio_publicacion,
                    stock_total,
                    stock_total,
                ),
            )
            nuevo = cur.fetchone()
            registrar_bitacora(
                cur=cur,
                libro_id=nuevo["id"],
                libro_titulo=nuevo["titulo"],
                tipo_movimiento=tipo_valido,
                cantidad=stock_total,
                stock_total_antes=0,
                stock_total_despues=stock_total,
                stock_disponible_antes=0,
                stock_disponible_despues=stock_total,
                responsable=responsable,
                motivo=f"Registro de nuevo título en catálogo ({tipo_valido})",
            )
        return redirect_with_msg("/libros", msg="Libro registrado y asentado en la bitácora.")
    except errors.UniqueViolation:
        return redirect_with_msg("/libros", err="Ya existe un libro registrado con ese ISBN.")
    except Exception:
        return redirect_with_msg("/libros", err="No se pudo registrar el libro. Verifica los datos.")


@app.get("/libros/{libro_id}/editar", response_class=HTMLResponse)
def form_editar_libro(request: Request, libro_id: int, err: Optional[str] = None):
    with get_db() as (_, cur):
        cur.execute("SELECT * FROM libros WHERE id = %s", (libro_id,))
        libro = cur.fetchone()
        if not libro:
            return redirect_with_msg("/libros", err="El libro solicitado no existe.")

        cur.execute(
            "SELECT COUNT(*) AS activos FROM prestamos WHERE libro_id = %s AND estado = 'Activo'",
            (libro_id,),
        )
        prestamos_activos = cur.fetchone()["activos"]

    return templates.TemplateResponse(
        request=request,
        name="libro_editar.html",
        context={
            "active_page": "libros",
            "libro": libro,
            "prestamos_activos": prestamos_activos,
            "err": err,
        },
    )


@app.post("/libros/{libro_id}/editar")
def actualizar_libro(
    libro_id: int,
    isbn: str = Form(...),
    titulo: str = Form(...),
    autor: str = Form(...),
    categoria: str = Form(...),
    anio_publicacion: int = Form(...),
    stock_total: int = Form(...),
):
    try:
        with get_db() as (_, cur):
            cur.execute("SELECT * FROM libros WHERE id = %s FOR UPDATE", (libro_id,))
            libro_actual = cur.fetchone()
            if not libro_actual:
                return redirect_with_msg("/libros", err="El libro solicitado no existe.")

            cur.execute(
                "SELECT COUNT(*) AS activos FROM prestamos WHERE libro_id = %s AND estado = 'Activo'",
                (libro_id,),
            )
            activos = cur.fetchone()["activos"]

            if stock_total < activos:
                return redirect_with_msg(
                    f"/libros/{libro_id}/editar",
                    err=f"No puedes reducir el stock total a {stock_total} porque hay {activos} préstamo(s) activo(s).",
                )

            nuevo_disponible = stock_total - activos
            cur.execute(
                """
                UPDATE libros
                SET isbn = %s, titulo = %s, autor = %s, categoria = %s,
                    anio_publicacion = %s, stock_total = %s, stock_disponible = %s
                WHERE id = %s
                """,
                (
                    isbn.strip(),
                    titulo.strip(),
                    autor.strip(),
                    categoria.strip(),
                    anio_publicacion,
                    stock_total,
                    nuevo_disponible,
                    libro_id,
                ),
            )

            delta = stock_total - libro_actual["stock_total"]
            if delta != 0:
                registrar_bitacora(
                    cur=cur,
                    libro_id=libro_id,
                    libro_titulo=titulo.strip(),
                    tipo_movimiento="Ajuste",
                    cantidad=delta,
                    stock_total_antes=libro_actual["stock_total"],
                    stock_total_despues=stock_total,
                    stock_disponible_antes=libro_actual["stock_disponible"],
                    stock_disponible_despues=nuevo_disponible,
                    responsable="Bibliotecario",
                    motivo="Ajuste manual de stock desde edición de libro",
                )
        return redirect_with_msg("/libros", msg="Libro actualizado correctamente.")
    except errors.UniqueViolation:
        return redirect_with_msg(f"/libros/{libro_id}/editar", err="Ese ISBN ya pertenece a otro libro.")
    except Exception:
        return redirect_with_msg(f"/libros/{libro_id}/editar", err="Error al actualizar el libro.")


@app.post("/libros/{libro_id}/eliminar")
def eliminar_libro(libro_id: int):
    try:
        with get_db() as (_, cur):
            cur.execute("SELECT * FROM libros WHERE id = %s FOR UPDATE", (libro_id,))
            libro = cur.fetchone()
            if not libro:
                return redirect_with_msg("/libros", err="El libro no existe.")

            cur.execute("DELETE FROM libros WHERE id = %s", (libro_id,))
            registrar_bitacora(
                cur=cur,
                libro_id=None,
                libro_titulo=libro["titulo"],
                tipo_movimiento="Eliminación",
                cantidad=-libro["stock_total"],
                stock_total_antes=libro["stock_total"],
                stock_total_despues=0,
                stock_disponible_antes=libro["stock_disponible"],
                stock_disponible_despues=0,
                responsable="Bibliotecario",
                motivo=f"Eliminación definitiva del catálogo (ISBN: {libro['isbn']})",
            )
        return redirect_with_msg("/libros", msg="Libro eliminado del catálogo y registrado en bitácora.")
    except errors.ForeignKeyViolation:
        return redirect_with_msg(
            "/libros",
            err="No se puede eliminar este libro porque tiene préstamos registrados en el historial.",
        )


# ==========================================
# MÓDULO DE ALMACÉN Y BITÁCORA EN TIEMPO REAL
# ==========================================

@app.get("/bitacora", response_class=HTMLResponse)
def ver_bitacora(
    request: Request,
    tipo: str = "",
    q: str = "",
    page: int = 1,
    msg: Optional[str] = None,
    err: Optional[str] = None,
):
    tipo_clean = tipo.strip()
    q_clean = q.strip()
    per_page = 20
    page = max(1, page)

    with get_db() as (_, cur):
        where_sql = " WHERE 1=1"
        params = []

        if tipo_clean:
            where_sql += " AND tipo_movimiento = %s"
            params.append(tipo_clean)

        if q_clean:
            where_sql += " AND (libro_titulo ILIKE %s OR responsable ILIKE %s OR COALESCE(motivo, '') ILIKE %s)"
            like = f"%{q_clean}%"
            params.extend([like, like, like])

        cur.execute(f"SELECT COUNT(*) AS total FROM bitacora_movimientos{where_sql}", params)
        total_resultados = cur.fetchone()["total"]
        total_pages = max(1, math.ceil(total_resultados / per_page))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * per_page

        cur.execute(
            f"""
            SELECT id, libro_id, libro_titulo, tipo_movimiento, cantidad,
                   stock_total_antes, stock_total_despues,
                   stock_disponible_antes, stock_disponible_despues,
                   responsable, motivo,
                   TO_CHAR(fecha_hora AT TIME ZONE 'America/Mexico_City', 'DD/MM/YYYY HH24:MI') AS fecha_formato
            FROM bitacora_movimientos
            {where_sql}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
        movimientos = cur.fetchall()

        cur.execute("""
            SELECT id, isbn, titulo, autor, stock_disponible, stock_total
            FROM libros
            ORDER BY titulo ASC
        """)
        libros_catalogo = cur.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="bitacora.html",
        context={
            "active_page": "bitacora",
            "movimientos": movimientos,
            "libros_catalogo": libros_catalogo,
            "tipo_actual": tipo_clean,
            "q": q_clean,
            "page": page,
            "total_pages": total_pages,
            "total_resultados": total_resultados,
            "msg": msg,
            "err": err,
        },
    )


@app.post("/bitacora/movimiento")
def registrar_movimiento_almacen(
    libro_id: int = Form(...),
    tipo_movimiento: str = Form(...),
    cantidad: int = Form(...),
    responsable: str = Form(...),
    motivo: str = Form(""),
):
    if tipo_movimiento not in ("Compra", "Donación", "Regalo/Baja"):
        return redirect_with_msg("/bitacora", err="Tipo de movimiento de almacén inválido.")
    if cantidad < 1:
        return redirect_with_msg("/bitacora", err="La cantidad debe ser al menos 1 ejemplar.")

    try:
        with get_db() as (_, cur):
            cur.execute(
                "SELECT id, titulo, stock_total, stock_disponible FROM libros WHERE id = %s FOR UPDATE",
                (libro_id,),
            )
            libro = cur.fetchone()
            if not libro:
                return redirect_with_msg("/bitacora", err="El libro seleccionado no existe.")

            total_antes = libro["stock_total"]
            disp_antes = libro["stock_disponible"]

            if tipo_movimiento in ("Compra", "Donación"):
                delta = cantidad
                total_despues = total_antes + cantidad
                disp_despues = disp_antes + cantidad
            else:
                # Regalo / Baja definitiva: solo se pueden retirar ejemplares disponibles en estante
                if disp_antes < cantidad:
                    return redirect_with_msg(
                        "/bitacora",
                        err=(
                            f"Solo hay {disp_antes} ejemplar(es) disponible(s) en estante de "
                            f"'{libro['titulo']}'. No puedes dar de baja o regalar {cantidad}."
                        ),
                    )
                delta = -cantidad
                total_despues = total_antes - cantidad
                disp_despues = disp_antes - cantidad

            cur.execute(
                """
                UPDATE libros
                SET stock_total = %s, stock_disponible = %s
                WHERE id = %s
                """,
                (total_despues, disp_despues, libro_id),
            )

            registrar_bitacora(
                cur=cur,
                libro_id=libro_id,
                libro_titulo=libro["titulo"],
                tipo_movimiento=tipo_movimiento,
                cantidad=delta,
                stock_total_antes=total_antes,
                stock_total_despues=total_despues,
                stock_disponible_antes=disp_antes,
                stock_disponible_despues=disp_despues,
                responsable=responsable,
                motivo=motivo or f"Movimiento de almacén: {tipo_movimiento}",
            )

        signo = f"+{delta}" if delta > 0 else str(delta)
        return redirect_with_msg(
            "/bitacora",
            msg=f"{tipo_movimiento} registrada ({signo} ej.) para '{libro['titulo']}'. Stock actualizado al instante.",
        )
    except Exception:
        return redirect_with_msg("/bitacora", err="No se pudo registrar el movimiento de almacén.")


# ==========================================
# MÓDULO DE USUARIOS (CRUD COMPLETO)
# ==========================================

@app.get("/usuarios", response_class=HTMLResponse)
def listar_usuarios(
    request: Request,
    q: str = "",
    tipo: str = "",
    msg: Optional[str] = None,
    err: Optional[str] = None,
):
    q_clean = q.strip()
    tipo_clean = tipo.strip()

    with get_db() as (_, cur):
        sql = """
            SELECT u.*,
                   (SELECT COUNT(*) FROM prestamos p WHERE p.usuario_id = u.id AND p.estado = 'Activo') AS prestamos_activos
            FROM usuarios u
            WHERE 1=1
        """
        params = []

        if q_clean:
            sql += " AND (u.nombre_completo ILIKE %s OR u.matricula ILIKE %s OR u.correo ILIKE %s)"
            like = f"%{q_clean}%"
            params.extend([like, like, like])

        if tipo_clean:
            sql += " AND u.tipo = %s"
            params.append(tipo_clean)

        sql += " ORDER BY u.id DESC"
        cur.execute(sql, params)
        usuarios = cur.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="usuarios.html",
        context={
            "active_page": "usuarios",
            "usuarios": usuarios,
            "q": q_clean,
            "tipo_actual": tipo_clean,
            "msg": msg,
            "err": err,
        },
    )


@app.post("/usuarios/crear")
def crear_usuario(
    matricula: str = Form(...),
    nombre_completo: str = Form(...),
    correo: str = Form(...),
    telefono: str = Form(""),
    tipo: str = Form(...),
):
    try:
        with get_db() as (_, cur):
            cur.execute(
                """
                INSERT INTO usuarios (matricula, nombre_completo, correo, telefono, tipo, activo)
                VALUES (%s, %s, %s, %s, %s, TRUE)
                """,
                (
                    matricula.strip().upper(),
                    nombre_completo.strip(),
                    correo.strip().lower(),
                    telefono.strip() or None,
                    tipo,
                ),
            )
        return redirect_with_msg("/usuarios", msg="Usuario registrado correctamente.")
    except errors.UniqueViolation:
        return redirect_with_msg("/usuarios", err="La matrícula o el correo ya están registrados.")
    except Exception:
        return redirect_with_msg("/usuarios", err="No se pudo registrar el usuario.")


@app.get("/usuarios/{usuario_id}/editar", response_class=HTMLResponse)
def form_editar_usuario(request: Request, usuario_id: int, err: Optional[str] = None):
    with get_db() as (_, cur):
        cur.execute("SELECT * FROM usuarios WHERE id = %s", (usuario_id,))
        usuario = cur.fetchone()
        if not usuario:
            return redirect_with_msg("/usuarios", err="El usuario solicitado no existe.")

    return templates.TemplateResponse(
        request=request,
        name="usuario_editar.html",
        context={
            "active_page": "usuarios",
            "usuario": usuario,
            "err": err,
        },
    )


@app.post("/usuarios/{usuario_id}/editar")
def actualizar_usuario(
    usuario_id: int,
    matricula: str = Form(...),
    nombre_completo: str = Form(...),
    correo: str = Form(...),
    telefono: str = Form(""),
    tipo: str = Form(...),
    activo: Optional[str] = Form(None),
):
    es_activo = activo is not None
    try:
        with get_db() as (_, cur):
            cur.execute(
                """
                UPDATE usuarios
                SET matricula = %s, nombre_completo = %s, correo = %s,
                    telefono = %s, tipo = %s, activo = %s
                WHERE id = %s
                """,
                (
                    matricula.strip().upper(),
                    nombre_completo.strip(),
                    correo.strip().lower(),
                    telefono.strip() or None,
                    tipo,
                    es_activo,
                    usuario_id,
                ),
            )
        return redirect_with_msg("/usuarios", msg="Usuario actualizado correctamente.")
    except errors.UniqueViolation:
        return redirect_with_msg(
            f"/usuarios/{usuario_id}/editar",
            err="La matrícula o el correo ya pertenecen a otro usuario.",
        )
    except Exception:
        return redirect_with_msg(f"/usuarios/{usuario_id}/editar", err="Error al actualizar el usuario.")


@app.post("/usuarios/{usuario_id}/eliminar")
def eliminar_usuario(usuario_id: int):
    try:
        with get_db() as (_, cur):
            cur.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
        return redirect_with_msg("/usuarios", msg="Usuario eliminado correctamente.")
    except errors.ForeignKeyViolation:
        return redirect_with_msg(
            "/usuarios",
            err="No se puede eliminar este usuario porque tiene préstamos registrados. Puedes desactivarlo desde Editar.",
        )


# ==========================================
# MÓDULO DE PRÉSTAMOS Y DEVOLUCIONES
# ==========================================

@app.get("/prestamos", response_class=HTMLResponse)
def listar_prestamos(
    request: Request,
    estado: str = "todos",
    q: str = "",
    msg: Optional[str] = None,
    err: Optional[str] = None,
):
    q_clean = q.strip()
    hoy = date.today().isoformat()

    with get_db() as (_, cur):
        sql = """
            SELECT p.id, p.fecha_prestamo, p.fecha_limite, p.fecha_devolucion,
                   p.estado, p.notas,
                   l.titulo AS libro_titulo, l.isbn AS libro_isbn,
                   u.nombre_completo AS usuario_nombre, u.matricula AS usuario_matricula,
                   CASE
                       WHEN p.estado = 'Activo' AND p.fecha_limite < CURRENT_DATE THEN 'Atrasado'
                       ELSE p.estado
                   END AS estado_real
            FROM prestamos p
            JOIN libros l ON l.id = p.libro_id
            JOIN usuarios u ON u.id = p.usuario_id
            WHERE 1=1
        """
        params = []

        if estado == "activos":
            sql += " AND p.estado = 'Activo'"
        elif estado == "atrasados":
            sql += " AND p.estado = 'Activo' AND p.fecha_limite < CURRENT_DATE"
        elif estado == "devueltos":
            sql += " AND p.estado = 'Devuelto'"

        if q_clean:
            sql += " AND (l.titulo ILIKE %s OR u.nombre_completo ILIKE %s OR u.matricula ILIKE %s)"
            like = f"%{q_clean}%"
            params.extend([like, like, like])

        sql += " ORDER BY CASE WHEN p.estado = 'Activo' THEN 0 ELSE 1 END, p.fecha_limite ASC, p.id DESC"
        cur.execute(sql, params)
        prestamos = cur.fetchall()

        cur.execute("""
            SELECT id, titulo, autor, stock_disponible
            FROM libros
            WHERE stock_disponible > 0
            ORDER BY titulo ASC
        """)
        libros_disponibles = cur.fetchall()

        cur.execute("""
            SELECT id, matricula, nombre_completo, tipo
            FROM usuarios
            WHERE activo = TRUE
            ORDER BY nombre_completo ASC
        """)
        usuarios_activos = cur.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="prestamos.html",
        context={
            "active_page": "prestamos",
            "prestamos": prestamos,
            "libros_disponibles": libros_disponibles,
            "usuarios_activos": usuarios_activos,
            "estado_actual": estado,
            "q": q_clean,
            "hoy": hoy,
            "msg": msg,
            "err": err,
        },
    )


@app.post("/prestamos/crear")
def crear_prestamo(
    libro_id: int = Form(...),
    usuario_id: int = Form(...),
    fecha_limite: str = Form(...),
    notas: str = Form(""),
):
    try:
        limite = date.fromisoformat(fecha_limite)
    except ValueError:
        return redirect_with_msg("/prestamos", err="Fecha límite inválida.")

    if limite < date.today():
        return redirect_with_msg("/prestamos", err="La fecha límite no puede ser anterior a hoy.")

    try:
        with get_db() as (_, cur):
            cur.execute("SELECT nombre_completo, matricula, activo FROM usuarios WHERE id = %s", (usuario_id,))
            usuario = cur.fetchone()
            if not usuario or not usuario["activo"]:
                return redirect_with_msg("/prestamos", err="El usuario seleccionado no está activo.")

            cur.execute(
                "SELECT titulo, stock_total, stock_disponible FROM libros WHERE id = %s FOR UPDATE",
                (libro_id,),
            )
            libro = cur.fetchone()
            if not libro or libro["stock_disponible"] <= 0:
                return redirect_with_msg("/prestamos", err="No hay ejemplares disponibles de este libro.")

            cur.execute(
                """
                INSERT INTO prestamos (libro_id, usuario_id, fecha_prestamo, fecha_limite, estado, notas)
                VALUES (%s, %s, CURRENT_DATE, %s, 'Activo', %s)
                """,
                (libro_id, usuario_id, limite, notas.strip() or None),
            )
            nuevo_disponible = libro["stock_disponible"] - 1
            cur.execute(
                "UPDATE libros SET stock_disponible = %s WHERE id = %s",
                (nuevo_disponible, libro_id),
            )
            registrar_bitacora(
                cur=cur,
                libro_id=libro_id,
                libro_titulo=libro["titulo"],
                tipo_movimiento="Préstamo",
                cantidad=-1,
                stock_total_antes=libro["stock_total"],
                stock_total_despues=libro["stock_total"],
                stock_disponible_antes=libro["stock_disponible"],
                stock_disponible_despues=nuevo_disponible,
                responsable=f"{usuario['nombre_completo']} ({usuario['matricula']})",
                motivo=notas.strip() or f"Préstamo con fecha límite {limite.isoformat()}",
            )
        return redirect_with_msg("/prestamos", msg="Préstamo registrado, stock descontado y bitácora actualizada.")
    except Exception:
        return redirect_with_msg("/prestamos", err="No se pudo registrar el préstamo.")


@app.post("/prestamos/{prestamo_id}/devolver")
def devolver_prestamo(prestamo_id: int):
    try:
        with get_db() as (_, cur):
            cur.execute(
                """
                SELECT p.libro_id, p.estado,
                       l.titulo AS libro_titulo, l.stock_total, l.stock_disponible,
                       u.nombre_completo, u.matricula
                FROM prestamos p
                JOIN libros l ON l.id = p.libro_id
                JOIN usuarios u ON u.id = p.usuario_id
                WHERE p.id = %s
                FOR UPDATE OF p, l
                """,
                (prestamo_id,),
            )
            prestamo = cur.fetchone()
            if not prestamo:
                return redirect_with_msg("/prestamos", err="Préstamo no encontrado.")
            if prestamo["estado"] == "Devuelto":
                return redirect_with_msg("/prestamos", err="Este préstamo ya fue devuelto anteriormente.")

            cur.execute(
                """
                UPDATE prestamos
                SET estado = 'Devuelto', fecha_devolucion = CURRENT_DATE
                WHERE id = %s
                """,
                (prestamo_id,),
            )
            nuevo_disponible = min(prestamo["stock_total"], prestamo["stock_disponible"] + 1)
            cur.execute(
                "UPDATE libros SET stock_disponible = %s WHERE id = %s",
                (nuevo_disponible, prestamo["libro_id"]),
            )
            registrar_bitacora(
                cur=cur,
                libro_id=prestamo["libro_id"],
                libro_titulo=prestamo["libro_titulo"],
                tipo_movimiento="Devolución",
                cantidad=1,
                stock_total_antes=prestamo["stock_total"],
                stock_total_despues=prestamo["stock_total"],
                stock_disponible_antes=prestamo["stock_disponible"],
                stock_disponible_despues=nuevo_disponible,
                responsable=f"{prestamo['nombre_completo']} ({prestamo['matricula']})",
                motivo=f"Devolución del préstamo #{prestamo_id}",
            )
        return redirect_with_msg("/prestamos", msg="Devolución registrada, ejemplar sumado al stock y bitácora actualizada.")
    except Exception:
        return redirect_with_msg("/prestamos", err="No se pudo registrar la devolución.")


@app.post("/prestamos/{prestamo_id}/eliminar")
def eliminar_prestamo(prestamo_id: int):
    try:
        with get_db() as (_, cur):
            cur.execute("SELECT estado FROM prestamos WHERE id = %s", (prestamo_id,))
            prestamo = cur.fetchone()
            if not prestamo:
                return redirect_with_msg("/prestamos", err="Préstamo no encontrado.")
            if prestamo["estado"] != "Devuelto":
                return redirect_with_msg(
                    "/prestamos",
                    err="Solo se pueden eliminar préstamos ya devueltos. Primero registra la devolución.",
                )

            cur.execute("DELETE FROM prestamos WHERE id = %s", (prestamo_id,))
        return redirect_with_msg("/prestamos", msg="Registro de préstamo eliminado del historial.")
    except Exception:
        return redirect_with_msg("/prestamos", err="Error al eliminar el registro.")