import os
import json
import uuid
import re
import math
import wave
import struct
import tempfile
import zipfile
import shutil

from kivy.app import App
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.switch import Switch
from kivy.uix.modalview import ModalView


# ==========================================
# PALETA DE COLORES (TEMA BEDROCK DARK)
# ==========================================
C_BG = (0.07, 0.08, 0.11, 1)          # Fondo principal (#12151C)
C_CARD = (0.11, 0.13, 0.18, 1)        # Fondo de tarjetas (#1C212E)
C_INPUT = (0.08, 0.10, 0.14, 1)       # Fondo de inputs (#141923)
C_BORDER = (0.20, 0.24, 0.32, 1)      # Borde sutil
C_PRIMARY = (0.18, 0.80, 0.44, 1)     # Verde Esmeralda (#2ECC71)
C_PRIMARY_DARK = (0.13, 0.60, 0.33, 1)
C_TEXT = (0.95, 0.96, 0.98, 1)        # Texto blanco suave
C_TEXT_MUTED = (0.58, 0.63, 0.72, 1)  # Texto secundario gris
C_DANGER = (0.91, 0.30, 0.24, 1)      # Rojo alerta
C_WARNING = (0.95, 0.61, 0.07, 1)     # Ámbar advertencia

Window.clearcolor = C_BG

# ==========================================
# CONFIGURACIÓN Y UTILIDADES
# ==========================================
# Android moderno utiliza almacenamiento con permisos limitados.
# Los proyectos se preparan en el espacio privado de la app y el paquete
# importable se exporta a Descargas mediante MediaStore.
OUTPUT_DIR = None


def obtener_directorio_proyectos():
    app = App.get_running_app()
    base = app.user_data_dir if app else os.path.join(os.path.expanduser("~"), ".bedrock_addon_studio")
    ruta = os.path.join(base, "proyectos")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def guardar_en_descargas_android(ruta_archivo, nombre_archivo, mime_type="application/zip"):
    """Guarda en Descargas usando MediaStore, sin permisos amplios."""
    from jnius import autoclass

    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    MediaStore = autoclass("android.provider.MediaStore")
    ContentValues = autoclass("android.content.ContentValues")
    Environment = autoclass("android.os.Environment")
    BuildVersion = autoclass("android.os.Build$VERSION")

    actividad = PythonActivity.mActivity
    resolver = actividad.getContentResolver()
    valores = ContentValues()
    valores.put(MediaStore.MediaColumns.DISPLAY_NAME, nombre_archivo)
    valores.put(MediaStore.MediaColumns.MIME_TYPE, mime_type)

    if int(BuildVersion.SDK_INT) >= 29:
        valores.put(MediaStore.MediaColumns.RELATIVE_PATH,
                    Environment.DIRECTORY_DOWNLOADS + "/Bedrock Addon Studio")
        valores.put(MediaStore.MediaColumns.IS_PENDING, 1)
        uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, valores)
        if uri is None:
            raise IOError("Android no pudo crear el archivo en Descargas.")
        try:
            with open(ruta_archivo, "rb") as origen:
                salida = resolver.openOutputStream(uri)
                if salida is None:
                    raise IOError("Android no permitió escribir el archivo.")
                try:
                    while True:
                        bloque = origen.read(1024 * 1024)
                        if not bloque:
                            break
                        salida.write(bloque)
                    salida.flush()
                finally:
                    salida.close()
            finalizados = ContentValues()
            finalizados.put(MediaStore.MediaColumns.IS_PENDING, 0)
            resolver.update(uri, finalizados, None, None)
            return "Descargas/Bedrock Addon Studio/" + nombre_archivo
        except Exception:
            try:
                resolver.delete(uri, None, None)
            except Exception:
                pass
            raise

    # Android 7/8/9: carpeta externa privada de la aplicación.
    directorio = actividad.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
    if directorio is None:
        raise IOError("Android no proporcionó una carpeta de almacenamiento.")
    destino = os.path.join(str(directorio.getAbsolutePath()), nombre_archivo)
    shutil.copy2(ruta_archivo, destino)
    return destino


def exportar_paquete_android(raiz, nombre_carpeta, crear_bp, crear_rp):
    """Crea un .mcaddon o .mcpack que Minecraft puede importar."""
    temporal = tempfile.mkdtemp(prefix="bedrock_addon_")
    try:
        if crear_bp and crear_rp:
            extension = ".mcaddon"
            carpetas = [nombre_carpeta + "_BP", nombre_carpeta + "_RP"]
        elif crear_bp:
            extension = ".mcpack"
            carpetas = [nombre_carpeta + "_BP"]
        else:
            extension = ".mcpack"
            carpetas = [nombre_carpeta + "_RP"]

        nombre_archivo = limpiar_nombre(nombre_carpeta) + extension
        zip_path = os.path.join(temporal, nombre_archivo)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as paquete:
            for carpeta in carpetas:
                ruta_carpeta = os.path.join(raiz, carpeta)
                for actual, _, archivos in os.walk(ruta_carpeta):
                    for archivo in archivos:
                        ruta_completa = os.path.join(actual, archivo)
                        if crear_bp and crear_rp:
                            ruta_relativa = os.path.relpath(ruta_completa, raiz)
                        else:
                            ruta_relativa = os.path.relpath(ruta_completa, ruta_carpeta)
                        paquete.write(ruta_completa, ruta_relativa)

        ubicacion = guardar_en_descargas_android(zip_path, nombre_archivo)
        return nombre_archivo, ubicacion
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def generar_uuid():
    return str(uuid.uuid4())


def guardar_json(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, indent=4, ensure_ascii=False)


def limpiar_nombre(nombre):
    nombre = re.sub(r'[\\/:*?"<>|]', "", nombre.strip())
    return nombre or "MiAddon"


def convertir_version(texto):
    partes = [int(x) for x in texto.strip().split(".")]
    if len(partes) != 3:
        raise ValueError("Formato de versión incorrecto. Usa X.X.X (ej. 1.0.0)")
    return partes


# ==========================================
# GESTOR DE EFECTOS DE SONIDO (AUTOGENERADOS)
# ==========================================
class GestorSonidos:
    """Genera efectos de sonido WAV sintéticos limpios sin necesitar archivos externos."""
    _instancia = None

    def __init__(self):
        self.sonidos = {}
        self.activo = True
        self.temp_dir = tempfile.gettempdir()
        self._inicializar_sonidos()

    @classmethod
    def obtener(cls):
        if cls._instancia is None:
            cls._instancia = GestorSonidos()
        return cls._instancia

    def _crear_wav(self, nombre_archivo, tonos, volumen=0.35):
        ruta = os.path.join(self.temp_dir, nombre_archivo)
        sample_rate = 44100
        frames = bytearray()

        for freq, duracion in tonos:
            num_samples = int(sample_rate * duracion)
            for i in range(num_samples):
                t = i / sample_rate
                # Envolvente suave (fade-in / fade-out) para evitar chasquidos
                env = 1.0
                fade_samples = int(sample_rate * 0.008)
                if i < fade_samples:
                    env = i / max(1, fade_samples)
                elif i > num_samples - fade_samples:
                    env = (num_samples - i) / max(1, fade_samples)

                valor = math.sin(2.0 * math.pi * freq * t) * volumen * env
                sample = int(max(-32767, min(32767, valor * 32767)))
                frames.extend(struct.pack("<h", sample))

        with wave.open(ruta, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(bytes(frames))

        return SoundLoader.load(ruta)

    def _inicializar_sonidos(self):
        try:
            # Clic suave de interfaz (tipo pop corto)
            self.sonidos["click"] = self._crear_wav(
                "ui_click_bedrock.wav", [(680, 0.035), (920, 0.03)], volumen=0.28
            )
            # Sonido de interruptor / selección
            self.sonidos["toggle"] = self._crear_wav(
                "ui_toggle_bedrock.wav", [(520, 0.04), (780, 0.045)], volumen=0.25
            )
            # Acorde ascendente de éxito al generar addon
            self.sonidos["success"] = self._crear_wav(
                "ui_success_bedrock.wav",
                [(523.25, 0.07), (659.25, 0.07), (783.99, 0.09), (1046.50, 0.16)],
                volumen=0.32
            )
            # Tono grave de error o advertencia
            self.sonidos["error"] = self._crear_wav(
                "ui_error_bedrock.wav", [(260, 0.09), (195, 0.14)], volumen=0.32
            )
        except Exception:
            pass

    def reproducir(self, tipo="click"):
        if not self.activo:
            return
        sonido = self.sonidos.get(tipo)
        if sonido:
            try:
                if sonido.state == "play":
                    sonido.stop()
                sonido.play()
            except Exception:
                pass


# ==========================================
# COMPONENTES UI PERSONALIZADOS
# ==========================================

class Tarjeta(BoxLayout):
    """Contenedor con fondo redondeado y borde sutil tipo App moderna."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.padding = dp(16)
        self.spacing = dp(12)
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))

        with self.canvas.before:
            Color(*C_CARD)
            self.bg_rect = RoundedRectangle(radius=[dp(16)])
            Color(*C_BORDER)
            self.border_line = Line(rounded_rectangle=(0, 0, 100, 100, dp(16)), width=1.1)

        self.bind(pos=self._actualizar_canvas, size=self._actualizar_canvas)

    def _actualizar_canvas(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_line.rounded_rectangle = (
            self.x, self.y, self.width, self.height, dp(16)
        )


class CampoModerno(BoxLayout):
    """Input de texto estilizado con etiqueta y borde reactivo al foco."""
    def __init__(self, titulo, placeholder="", valor_inicial="", **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.spacing = dp(6)
        self.size_hint_y = None
        self.height = dp(74)

        lbl = Label(
            text=titulo,
            color=C_TEXT_MUTED,
            font_size="12sp",
            bold=True,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(20)
        )
        lbl.bind(size=lbl.setter("text_size"))
        self.add_widget(lbl)

        self.input = TextInput(
            text=valor_inicial,
            hint_text=placeholder,
            hint_text_color=(0.4, 0.45, 0.55, 1),
            foreground_color=C_TEXT,
            cursor_color=C_PRIMARY,
            selection_color=(0.18, 0.80, 0.44, 0.3),
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            multiline=False,
            font_size="15sp",
            padding=[dp(14), dp(13), dp(14), dp(13)],
            size_hint_y=None,
            height=dp(46)
        )

        with self.input.canvas.before:
            Color(*C_INPUT)
            self.in_bg = RoundedRectangle(radius=[dp(10)])
            self.border_color = Color(*C_BORDER)
            self.in_border = Line(rounded_rectangle=(0, 0, 100, 100, dp(10)), width=1.2)

        self.input.bind(pos=self._update_input_bg, size=self._update_input_bg)
        self.input.bind(focus=self._on_focus)
        self.add_widget(self.input)

    def _update_input_bg(self, instance, *args):
        self.in_bg.pos = instance.pos
        self.in_bg.size = instance.size
        self.in_border.rounded_rectangle = (
            instance.x, instance.y, instance.width, instance.height, dp(10)
        )

    def _on_focus(self, instance, focused):
        self.border_color.rgba = C_PRIMARY if focused else C_BORDER
        if focused:
            GestorSonidos.obtener().reproducir("click")

    @property
    def text(self):
        return self.input.text

    @text.setter
    def text(self, val):
        self.input.text = val


class BotonRedondeado(Button):
    """Botón moderno con esquinas redondeadas, efecto táctil y sonido integrado."""
    def __init__(self, bg_color=C_PRIMARY, text_color=(0.05, 0.08, 0.06, 1),
                 outlined=False, sonido="click", **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = text_color
        self.bold = True
        self.bg_color = bg_color
        self.outlined = outlined
        self.sonido = sonido

        with self.canvas.before:
            self.rect_color = Color(*(C_CARD if outlined else bg_color))
            self.rect = RoundedRectangle(radius=[dp(12)])
            if outlined:
                Color(*C_BORDER)
                self.line = Line(rounded_rectangle=(0, 0, 100, 100, dp(12)), width=1.2)

        self.bind(pos=self._update_canvas, size=self._update_canvas, state=self._on_state)

    def _update_canvas(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        if self.outlined:
            self.line.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

    def _on_state(self, instance, state):
        if state == "down" and self.sonido:
            GestorSonidos.obtener().reproducir(self.sonido)

        if self.outlined:
            self.rect_color.rgba = C_BORDER if state == "down" else C_CARD
        else:
            r, g, b, a = self.bg_color
            self.rect_color.rgba = (r * 0.8, g * 0.8, b * 0.8, a) if state == "down" else self.bg_color


# ==========================================
# APLICACIÓN PRINCIPAL
# ==========================================

class BedrockGenerator(App):

    def build(self):
        self.title = "Bedrock Addon Studio"
        self.output_dir = obtener_directorio_proyectos()
        self.gestor_sonidos = GestorSonidos.obtener()
        self.tipo_seleccionado = "Behavior Pack + Resource Pack"

        raiz = BoxLayout(orientation="vertical")

        # --- BARRA SUPERIOR (APP BAR) ---
        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(76),
            padding=[dp(18), dp(14), dp(18), dp(10)]
        )
        with header.canvas.before:
            Color(*C_CARD)
            self.header_bg = RoundedRectangle(radius=[0, 0, dp(20), dp(20)])
        header.bind(pos=self._upd_header, size=self._upd_header)

        box_titulos = BoxLayout(orientation="vertical")
        lbl_titulo = Label(
            text="BEDROCK [color=#2ECC71]STUDIO[/color]",
            markup=True,
            font_size="21sp",
            bold=True,
            color=C_TEXT,
            halign="left",
            valign="bottom"
        )
        lbl_titulo.bind(size=lbl_titulo.setter("text_size"))

        lbl_sub = Label(
            text="Generador profesional de Addons para Minecraft",
            font_size="12sp",
            color=C_TEXT_MUTED,
            halign="left",
            valign="top"
        )
        lbl_sub.bind(size=lbl_sub.setter("text_size"))

        box_titulos.add_widget(lbl_titulo)
        box_titulos.add_widget(lbl_sub)

        # Botón rápido para silenciar / activar sonidos de la app
        self.btn_mute = BotonRedondeado(
            text="SFX: ON",
            outlined=True,
            text_color=C_PRIMARY,
            font_size="11sp",
            sonido=None,
            size_hint=(None, None),
            size=(dp(76), dp(36)),
            pos_hint={"center_y": 0.5}
        )
        self.btn_mute.bind(on_press=self._alternar_sonido)

        header.add_widget(box_titulos)
        header.add_widget(self.btn_mute)
        raiz.add_widget(header)

        # --- CONTENIDO DESPLAZABLE ---
        scroll = ScrollView(bar_width=dp(3), bar_color=C_PRIMARY)
        contenido = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(16), dp(16), dp(16), dp(24)],
            spacing=dp(16)
        )
        contenido.bind(minimum_height=contenido.setter("height"))

        # TARJETA 1: INFORMACIÓN BÁSICA
        card_info = Tarjeta()
        card_info.add_widget(self._titulo_tarjeta("INFORMACIÓN DEL PROYECTO"))

        self.nombre = CampoModerno("Nombre del Addon", "Ej. Espadas Míticas", "Mi Addon")
        self.carpeta = CampoModerno("Nombre de la Carpeta", "Sin espacios ni símbolos", "MiAddon")
        self.descripcion = CampoModerno("Descripción", "Breve resumen del addon", "Addon para Minecraft Bedrock")

        card_info.add_widget(self.nombre)
        card_info.add_widget(self.carpeta)
        card_info.add_widget(self.descripcion)

        # Fila de 2 columnas para Versiones
        fila_versiones = GridLayout(cols=2, spacing=dp(12), size_hint_y=None, height=dp(74))
        self.version = CampoModerno("Versión", "1.0.0", "1.0.0")
        self.engine = CampoModerno("Min. Engine", "1.21.0", "1.21.0")
        fila_versiones.add_widget(self.version)
        fila_versiones.add_widget(self.engine)
        card_info.add_widget(fila_versiones)

        contenido.add_widget(card_info)

        # TARJETA 2: ESTRUCTURA DEL ADDON (SELECTOR TIPO PILL)
        card_tipo = Tarjeta()
        card_tipo.add_widget(self._titulo_tarjeta("ESTRUCTURA DE PAQUETES"))

        self.botones_tipo = {}
        opciones = [
            ("Behavior Pack + Resource Pack", "BP + RP (Completo)"),
            ("Behavior Pack", "Solo Behavior Pack (BP)"),
            ("Resource Pack", "Solo Resource Pack (RP)")
        ]

        for valor_real, etiqueta in opciones:
            btn = Button(
                text=etiqueta,
                size_hint_y=None,
                height=dp(44),
                font_size="14sp",
                bold=True,
                background_normal="",
                background_color=(0, 0, 0, 0)
            )
            btn.valor_real = valor_real
            btn.bind(on_press=self._seleccionar_tipo)
            self.botones_tipo[valor_real] = btn
            card_tipo.add_widget(btn)

        self._actualizar_estilos_tipo()
        contenido.add_widget(card_tipo)

        # TARJETA 3: SCRIPT API
        card_script = Tarjeta()
        fila_script = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46))

        textos_script = BoxLayout(orientation="vertical")
        lbl_sc_tit = Label(
            text="Incluir Script API (@minecraft/server)",
            font_size="14sp",
            bold=True,
            color=C_TEXT,
            halign="left",
            valign="bottom"
        )
        lbl_sc_tit.bind(size=lbl_sc_tit.setter("text_size"))

        lbl_sc_sub = Label(
            text="Crea scripts/main.js listo para programar",
            font_size="11sp",
            color=C_TEXT_MUTED,
            halign="left",
            valign="top"
        )
        lbl_sc_sub.bind(size=lbl_sc_sub.setter("text_size"))

        textos_script.add_widget(lbl_sc_tit)
        textos_script.add_widget(lbl_sc_sub)

        self.script = Switch(active=True, size_hint_x=None, width=dp(65))
        self.script.bind(active=lambda *a: self.gestor_sonidos.reproducir("toggle"))

        fila_script.add_widget(textos_script)
        fila_script.add_widget(self.script)
        card_script.add_widget(fila_script)
        contenido.add_widget(card_script)

        # BOTONES DE ACCIÓN
        btn_generar = BotonRedondeado(
            text="GENERAR ADDON",
            bg_color=C_PRIMARY,
            text_color=(0.04, 0.08, 0.05, 1),
            font_size="16sp",
            sonido="click",
            size_hint_y=None,
            height=dp(54)
        )
        btn_generar.bind(on_press=self.generar)
        contenido.add_widget(btn_generar)

        btn_limpiar = BotonRedondeado(
            text="RESTABLECER CAMPOS",
            text_color=C_TEXT_MUTED,
            outlined=True,
            font_size="13sp",
            sonido="toggle",
            size_hint_y=None,
            height=dp(44)
        )
        btn_limpiar.bind(on_press=self.limpiar)
        contenido.add_widget(btn_limpiar)

        # RUTA DE SALIDA (FOOTER)
        lbl_ruta = Label(
            text="Los paquetes se exportan a Descargas / Bedrock Addon Studio",
            font_size="11sp",
            color=C_TEXT_MUTED,
            halign="center",
            size_hint_y=None,
            height=dp(42)
        )
        lbl_ruta.bind(size=lbl_ruta.setter("text_size"))
        contenido.add_widget(lbl_ruta)

        scroll.add_widget(contenido)
        raiz.add_widget(scroll)
        return raiz

    def _alternar_sonido(self, instance):
        self.gestor_sonidos.activo = not self.gestor_sonidos.activo
        if self.gestor_sonidos.activo:
            self.btn_mute.text = "SFX: ON"
            self.btn_mute.color = C_PRIMARY
            self.gestor_sonidos.reproducir("toggle")
        else:
            self.btn_mute.text = "SFX: OFF"
            self.btn_mute.color = C_TEXT_MUTED

    def _upd_header(self, instance, *args):
        self.header_bg.pos = instance.pos
        self.header_bg.size = instance.size

    def _titulo_tarjeta(self, texto):
        lbl = Label(
            text=texto,
            font_size="11sp",
            bold=True,
            color=C_PRIMARY,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(18)
        )
        lbl.bind(size=lbl.setter("text_size"))
        return lbl

    def _seleccionar_tipo(self, instance):
        self.gestor_sonidos.reproducir("toggle")
        self.tipo_seleccionado = instance.valor_real
        self._actualizar_estilos_tipo()

    def _actualizar_estilos_tipo(self):
        for valor, btn in self.botones_tipo.items():
            activo = (valor == self.tipo_seleccionado)
            btn.canvas.before.clear()
            with btn.canvas.before:
                if activo:
                    Color(0.18, 0.80, 0.44, 0.16)
                    RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(10)])
                    Color(*C_PRIMARY)
                    Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, dp(10)), width=1.4)
                else:
                    Color(*C_INPUT)
                    RoundedRectangle(pos=btn.pos, size=btn.size, radius=[dp(10)])
                    Color(*C_BORDER)
                    Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, dp(10)), width=1)
            btn.color = C_PRIMARY if activo else C_TEXT_MUTED
            btn.bind(pos=lambda *a: self._actualizar_estilos_tipo(),
                     size=lambda *a: self._actualizar_estilos_tipo())

    # ======================================
    # LÓGICA DE CREACIÓN DE PACKS
    # ======================================

    def crear_bp(self, raiz, nombre, descripcion, version, engine, uuid_bp, usar_script):
        ruta = os.path.join(raiz, nombre + "_BP")
        os.makedirs(ruta, exist_ok=False)

        modules = [{"type": "data", "uuid": generar_uuid(), "version": version}]
        dependencies = []

        if usar_script:
            scripts_dir = os.path.join(ruta, "scripts")
            os.makedirs(scripts_dir, exist_ok=False)

            modules.append({
                "type": "script",
                "language": "javascript",
                "uuid": generar_uuid(),
                "version": version,
                "entry": "scripts/main.js"
            })

            dependencies.append({
                "module_name": "@minecraft/server",
                "version": "2.0.0"
            })

            codigo = (
                'import { world } from "@minecraft/server";\n\n'
                'world.afterEvents.worldLoad.subscribe(() => {\n'
                '    console.warn("Addon cargado correctamente.");\n'
                '});\n'
            )

            with open(os.path.join(scripts_dir, "main.js"), "w", encoding="utf-8") as archivo:
                archivo.write(codigo)

        manifest = {
            "format_version": 2,
            "header": {
                "name": nombre + " BP",
                "description": descripcion,
                "uuid": uuid_bp,
                "version": version,
                "min_engine_version": engine
            },
            "modules": modules
        }

        if dependencies:
            manifest["dependencies"] = dependencies

        guardar_json(os.path.join(ruta, "manifest.json"), manifest)

    def crear_rp(self, raiz, nombre, descripcion, version, engine, uuid_rp):
        ruta = os.path.join(raiz, nombre + "_RP")
        os.makedirs(ruta, exist_ok=False)

        manifest = {
            "format_version": 2,
            "header": {
                "name": nombre + " RP",
                "description": descripcion,
                "uuid": uuid_rp,
                "version": version,
                "min_engine_version": engine
            },
            "modules": [
                {
                    "type": "resources",
                    "uuid": generar_uuid(),
                    "version": version
                }
            ]
        }

        guardar_json(os.path.join(ruta, "manifest.json"), manifest)

    # ======================================
    # GENERAR Y LIMPIAR
    # ======================================

    def generar(self, instancia):
        nombre = limpiar_nombre(self.nombre.text)
        nombre_carpeta = limpiar_nombre(self.carpeta.text)
        descripcion = self.descripcion.text.strip()

        if not self.nombre.text.strip():
            self.mensaje("Faltan datos", "Escribe un nombre para el addon.", tipo="error")
            return

        try:
            version = convertir_version(self.version.text)
            engine = convertir_version(self.engine.text)
        except ValueError as error:
            self.mensaje("Versión inválida", str(error), tipo="error")
            return

        tipo = self.tipo_seleccionado
        crear_bp = tipo in ["Behavior Pack", "Behavior Pack + Resource Pack"]
        crear_rp = tipo in ["Resource Pack", "Behavior Pack + Resource Pack"]
        usar_script = self.script.active

        if usar_script and not crear_bp:
            self.mensaje(
                "Incompatibilidad",
                "La Script API requiere un Behavior Pack activado.",
                tipo="warning"
            )
            return

        raiz = os.path.join(self.output_dir, nombre_carpeta)

        if os.path.exists(raiz):
            self.mensaje(
                "Carpeta existente",
                f"Ya existe '{nombre_carpeta}' en el directorio.\nCambia el nombre de carpeta.",
                tipo="warning"
            )
            return

        try:
            os.makedirs(raiz)

            if crear_bp:
                self.crear_bp(raiz, nombre, descripcion, version, engine, generar_uuid(), usar_script)

            if crear_rp:
                self.crear_rp(raiz, nombre, descripcion, version, engine, generar_uuid())

            detalles = []
            if crear_bp:
                detalles.append("• BP / manifest.json")
                if usar_script:
                    detalles.append("• BP / scripts / main.js")
            if crear_rp:
                detalles.append("• RP / manifest.json")

            nombre_paquete, ubicacion = exportar_paquete_android(
                raiz, nombre_carpeta, crear_bp, crear_rp
            )
            resultado = (
                "Estructura creada correctamente:\\n" + "\\n".join(detalles) +
                f"\\n\\nPaquete listo para Minecraft:\\n{nombre_paquete}" +
                f"\\n\\nUbicación:\\n{ubicacion}" +
                "\\n\\nAbre el archivo desde Descargas para importarlo en Minecraft."
            )
            self.mensaje("¡Addon Generado!", resultado, tipo="success")

        except Exception as error:
            try:
                if os.path.isdir(raiz):
                    shutil.rmtree(raiz, ignore_errors=True)
            except Exception:
                pass
            self.mensaje("Error del sistema", f"No se pudo crear o exportar:\n{error}", tipo="error")

    def limpiar(self, instancia):
        self.nombre.text = ""
        self.carpeta.text = ""
        self.descripcion.text = ""
        self.version.text = "1.0.0"
        self.engine.text = "1.21.0"
        self.script.active = True
        self.tipo_seleccionado = "Behavior Pack + Resource Pack"
        self._actualizar_estilos_tipo()

    # ======================================
    # MODAL / POPUP MODERNO
    # ======================================

    def mensaje(self, titulo, texto, tipo="success"):
        if tipo == "success":
            self.gestor_sonidos.reproducir("success")
        else:
            self.gestor_sonidos.reproducir("error")

        color_acento = {
            "success": C_PRIMARY,
            "warning": C_WARNING,
            "error": C_DANGER
        }.get(tipo, C_PRIMARY)

        modal = ModalView(
            size_hint=(0.88, None),
            height=dp(300),
            background="",
            background_color=(0, 0, 0, 0.72)
        )

        tarjeta = Tarjeta()
        tarjeta.size_hint_y = 1

        lbl_tit = Label(
            text=titulo,
            font_size="18sp",
            bold=True,
            color=color_acento,
            halign="left",
            size_hint_y=None,
            height=dp(30)
        )
        lbl_tit.bind(size=lbl_tit.setter("text_size"))

        lbl_msg = Label(
            text=texto,
            font_size="13sp",
            color=C_TEXT,
            halign="left",
            valign="top"
        )
        lbl_msg.bind(size=lbl_msg.setter("text_size"))

        btn_ok = BotonRedondeado(
            text="ENTENDIDO",
            bg_color=color_acento,
            text_color=(0.05, 0.05, 0.05, 1) if tipo != "error" else (1, 1, 1, 1),
            sonido="click",
            size_hint_y=None,
            height=dp(44)
        )
        btn_ok.bind(on_press=modal.dismiss)

        tarjeta.add_widget(lbl_tit)
        tarjeta.add_widget(lbl_msg)
        tarjeta.add_widget(btn_ok)

        modal.add_widget(tarjeta)
        modal.open()


if __name__ == "__main__":
    BedrockGenerator().run()
