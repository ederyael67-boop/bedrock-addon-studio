import os
import json
import uuid
import re
import math
import wave
import struct
import tempfile
import zipfile

from kivy.app import App
from kivy.core.window import Window
from kivy.core.clipboard import Clipboard
from kivy.core.audio import SoundLoader
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.uix.switch import Switch
from kivy.uix.modalview import ModalView
from kivy.uix.filechooser import FileChooserListView
from kivy.utils import platform

# ==========================================
# RUTA DE ALMACENAMIENTO COMPATIBLE CON ANDROID
# ==========================================
if platform == "android":
    try:
        from android.storage import primary_external_storage_path
        OUTPUT_DIR = os.path.join(primary_external_storage_path(), "Bedrock Addon Generator")
    except Exception:
        OUTPUT_DIR = "/storage/emulated/0/Bedrock Addon Generator"
else:
    OUTPUT_DIR = os.path.join(os.path.expanduser("~"), "Bedrock Addon Generator")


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
        os.makedirs(OUTPUT_DIR, exist_ok=True)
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
        self.autor = CampoModerno("Autor / Creador", "Nombre del autor", "Edercraft")

        card_info.add_widget(self.nombre)
        card_info.add_widget(self.carpeta)
        card_info.add_widget(self.descripcion)
        card_info.add_widget(self.autor)

        lbl_licencia = Label(
            text="Licencia: All Rights Reserved (Todos los derechos reservados)",
            font_size="11sp", color=C_TEXT_MUTED,
            halign="left", valign="middle",
            size_hint_y=None, height=dp(24)
        )
        lbl_licencia.bind(size=lbl_licencia.setter("text_size"))
        card_info.add_widget(lbl_licencia)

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

        # Version de @minecraft/server
        card_script.add_widget(self._titulo_tarjeta("VERSIÓN DE @minecraft/server"))
        self.version_server = Spinner(
            text="2.11.0",
            values=(
                "2.11.0", "2.10.0", "2.9.0", "2.8.0", "2.7.0",
                "2.6.0", "2.5.0", "2.4.0", "2.3.0", "2.2.0",
                "2.1.0", "2.0.0", "1.19.0", "1.18.0", "1.17.0",
                "1.16.0", "1.15.0", "1.14.0", "1.13.0", "1.12.0",
                "1.11.0", "1.10.0", "1.9.0", "1.8.0", "1.7.0",
                "1.6.0", "1.5.0", "1.4.0", "1.3.0", "1.2.0",
                "1.1.0", "1.0.0"
            ),
            size_hint_y=None,
            height=dp(46),
            background_normal="",
            background_color=C_INPUT,
            color=C_TEXT,
            font_size="14sp"
        )
        card_script.add_widget(self.version_server)

        # Opcion para incluir la API de formularios / interfaz
        fila_ui = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48))
        textos_ui = BoxLayout(orientation="vertical")
        lbl_ui_tit = Label(
            text="Incluir @minecraft/server-ui",
            font_size="14sp", bold=True, color=C_TEXT,
            halign="left", valign="bottom"
        )
        lbl_ui_tit.bind(size=lbl_ui_tit.setter("text_size"))
        lbl_ui_sub = Label(
            text="Para ActionFormData, ModalFormData y formularios",
            font_size="10sp", color=C_TEXT_MUTED,
            halign="left", valign="top"
        )
        lbl_ui_sub.bind(size=lbl_ui_sub.setter("text_size"))
        textos_ui.add_widget(lbl_ui_tit)
        textos_ui.add_widget(lbl_ui_sub)
        self.incluir_server_ui = Switch(
            active=False, size_hint_x=None, width=dp(65)
        )
        self.incluir_server_ui.bind(
            active=lambda *a: self.gestor_sonidos.reproducir("toggle")
        )
        fila_ui.add_widget(textos_ui)
        fila_ui.add_widget(self.incluir_server_ui)
        card_script.add_widget(fila_ui)

        self.version_server_ui = Spinner(
            text="2.3.0",
            values=("2.3.0", "2.2.0", "2.1.0", "2.0.0", "1.3.0", "1.2.0", "1.1.0", "1.0.0"),
            size_hint_y=None,
            height=dp(46),
            background_normal="",
            background_color=C_INPUT,
            color=C_TEXT,
            font_size="14sp"
        )
        card_script.add_widget(self.version_server_ui)
        aviso_api = Label(
            text="Las versiones mostradas son versiones estables. Elige una compatible con las funciones que use tu código.",
            font_size="10sp", color=C_WARNING,
            halign="left", valign="top",
            size_hint_y=None, height=dp(34)
        )
        aviso_api.bind(size=aviso_api.setter("text_size"))
        card_script.add_widget(aviso_api)
        contenido.add_widget(card_script)

        # TARJETA 4: METADATOS PARA MANTENER LOGROS
        card_logros = Tarjeta()

        fila_logros = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(54)
        )

        textos_logros = BoxLayout(orientation="vertical")

        lbl_logros_tit = Label(
            text="Incluir product_type: addon",
            font_size="14sp",
            bold=True,
            color=C_TEXT,
            halign="left",
            valign="bottom"
        )
        lbl_logros_tit.bind(size=lbl_logros_tit.setter("text_size"))

        lbl_logros_sub = Label(
            text="Etiqueta el paquete como complemento en el manifest",
            font_size="11sp",
            color=C_TEXT_MUTED,
            halign="left",
            valign="top"
        )
        lbl_logros_sub.bind(size=lbl_logros_sub.setter("text_size"))

        textos_logros.add_widget(lbl_logros_tit)
        textos_logros.add_widget(lbl_logros_sub)

        # Activado: incluye product_type=addon y los metadatos asociados.
        # Desactivado: no añade el bloque metadata.
        self.mantener_logros = Switch(
            active=True,
            size_hint_x=None,
            width=dp(65)
        )
        self.mantener_logros.bind(
            active=lambda *a: self.gestor_sonidos.reproducir("toggle")
        )

        fila_logros.add_widget(textos_logros)
        fila_logros.add_widget(self.mantener_logros)
        card_logros.add_widget(fila_logros)

        aviso_logros = Label(
            text="Nota: product_type no garantiza mantener los logros. "
                 "La disponibilidad de logros depende de las reglas actuales de Minecraft.",
            font_size="10sp",
            color=C_WARNING,
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(48)
        )
        aviso_logros.bind(size=aviso_logros.setter("text_size"))
        card_logros.add_widget(aviso_logros)

        contenido.add_widget(card_logros)

        # ACCESO AL ACTUALIZADOR DE MANIFEST EN VENTANA INDEPENDIENTE
        card_importar = Tarjeta()
        card_importar.add_widget(self._titulo_tarjeta("ACTUALIZAR MANIFEST EXISTENTE"))
        lbl_importar = Label(
            text="Abre una ventana independiente para pegar un manifest, elegir qué datos cambiar y añadir metadata opcional.",
            font_size="11sp", color=C_TEXT_MUTED,
            halign="left", valign="top",
            size_hint_y=None, height=dp(42)
        )
        lbl_importar.bind(size=lbl_importar.setter("text_size"))
        card_importar.add_widget(lbl_importar)

        btn_abrir_actualizador = BotonRedondeado(
            text="ABRIR ACTUALIZADOR DE MANIFEST",
            bg_color=C_PRIMARY,
            text_color=(0.04, 0.08, 0.05, 1),
            font_size="13sp", sonido="click",
            size_hint_y=None, height=dp(50)
        )
        btn_abrir_actualizador.bind(on_press=self.abrir_actualizador_manifest)
        card_importar.add_widget(btn_abrir_actualizador)

        btn_copiar_manifest = BotonRedondeado(
            text="COPIAR ÚLTIMO JSON ACTUALIZADO",
            text_color=C_TEXT_MUTED, outlined=True,
            font_size="11sp", sonido="click",
            size_hint_y=None, height=dp(42)
        )
        btn_copiar_manifest.bind(on_press=self.copiar_manifest_actualizado)
        card_importar.add_widget(btn_copiar_manifest)

        self.manifest_pegado = TextInput(text="", multiline=True)
        self.manifest_actualizado_json = None
        contenido.add_widget(card_importar)

        # GENERADOR DE ICONOS PARA PACKS
        card_iconos = Tarjeta()
        card_iconos.add_widget(self._titulo_tarjeta("GENERADOR DE ICONOS"))
        lbl_iconos = Label(
            text="Convierte una imagen en pack_icon.png con recorte cuadrado y tamaño 256 × 256.",
            font_size="11sp", color=C_TEXT_MUTED, halign="left", valign="top",
            size_hint_y=None, height=dp(36)
        )
        lbl_iconos.bind(size=lbl_iconos.setter("text_size"))
        card_iconos.add_widget(lbl_iconos)

        self.icono_origen_label = Label(
            text="Imagen de origen: todavía no seleccionada",
            font_size="11sp", color=C_TEXT_MUTED, halign="left", valign="middle",
            size_hint_y=None, height=dp(28)
        )
        self.icono_origen_label.bind(size=self.icono_origen_label.setter("text_size"))
        card_iconos.add_widget(self.icono_origen_label)

        self.icono_destino_label = Label(
            text="Carpeta de destino: todavía no seleccionada",
            font_size="11sp", color=C_TEXT_MUTED, halign="left", valign="middle",
            size_hint_y=None, height=dp(28)
        )
        self.icono_destino_label.bind(size=self.icono_destino_label.setter("text_size"))
        card_iconos.add_widget(self.icono_destino_label)

        self.ruta_imagen_icono = ""
        self.ruta_destino_icono = ""
        fila_iconos = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))

        btn_seleccionar_imagen = BotonRedondeado(
            text="ELEGIR IMAGEN", outlined=True, text_color=C_TEXT,
            font_size="11sp", size_hint_x=1
        )
        btn_seleccionar_imagen.bind(on_press=self.seleccionar_imagen_icono)
        btn_seleccionar_destino = BotonRedondeado(
            text="ELEGIR CARPETA DEL PACK", outlined=True, text_color=C_TEXT,
            font_size="10sp", size_hint_x=1
        )
        btn_seleccionar_destino.bind(on_press=self.seleccionar_destino_icono)
        fila_iconos.add_widget(btn_seleccionar_imagen)
        fila_iconos.add_widget(btn_seleccionar_destino)
        card_iconos.add_widget(fila_iconos)

        btn_generar_icono = BotonRedondeado(
            text="GENERAR pack_icon.png", text_color=(0.04, 0.08, 0.05, 1),
            font_size="12sp", size_hint_y=None, height=dp(48)
        )
        btn_generar_icono.bind(on_press=self.generar_icono_pack)
        card_iconos.add_widget(btn_generar_icono)
        contenido.add_widget(card_iconos)

        # REVISOR DE ADDONS
        card_revisor = Tarjeta()
        card_revisor.add_widget(self._titulo_tarjeta("REVISAR ADDONS"))
        lbl_revisor = Label(
            text="Analiza un .mcaddon, .mcpack, .zip o una carpeta extraída. "
                 "Revisa manifests, JSON, UUID duplicados, dependencias y módulos Script API.",
            font_size="11sp", color=C_TEXT_MUTED, halign="left", valign="top",
            size_hint_y=None, height=dp(48)
        )
        lbl_revisor.bind(size=lbl_revisor.setter("text_size"))
        card_revisor.add_widget(lbl_revisor)

        btn_revisar_archivo = BotonRedondeado(
            text="REVISAR ARCHIVO (.mcaddon / .mcpack / .zip)",
            outlined=True, text_color=C_TEXT, font_size="11sp",
            size_hint_y=None, height=dp(48)
        )
        btn_revisar_archivo.bind(on_press=self.seleccionar_addon_archivo)
        card_revisor.add_widget(btn_revisar_archivo)

        btn_revisar_carpeta = BotonRedondeado(
            text="REVISAR CARPETA EXTRAÍDA",
            outlined=True, text_color=C_TEXT, font_size="11sp",
            size_hint_y=None, height=dp(44)
        )
        btn_revisar_carpeta.bind(on_press=self.seleccionar_addon_carpeta)
        card_revisor.add_widget(btn_revisar_carpeta)
        contenido.add_widget(card_revisor)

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
            text=f"Ruta de guardado:\n{OUTPUT_DIR}",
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

    def crear_bp(self, raiz, nombre, descripcion, version, engine, uuid_bp, usar_script, mantener_logros, version_server, incluir_server_ui, version_server_ui, autor):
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
                "version": version_server
            })

            if incluir_server_ui:
                dependencies.append({
                    "module_name": "@minecraft/server-ui",
                    "version": version_server_ui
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

        manifest["metadata"] = {
            "authors": [autor],
            "license": "All Rights Reserved"
        }
        if mantener_logros:
            manifest["metadata"]["product_type"] = "addon"

        guardar_json(os.path.join(ruta, "manifest.json"), manifest)

    def crear_rp(self, raiz, nombre, descripcion, version, engine, uuid_rp, autor):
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
        manifest["metadata"] = {
            "authors": [autor],
            "license": "All Rights Reserved"
        }

        guardar_json(os.path.join(ruta, "manifest.json"), manifest)

    # ======================================
    # GENERAR Y LIMPIAR
    # ======================================

    def generar(self, instancia):
        nombre = limpiar_nombre(self.nombre.text)
        nombre_carpeta = limpiar_nombre(self.carpeta.text)
        descripcion = self.descripcion.text.strip()
        autor = self.autor.text.strip() or "Edercraft"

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
        mantener_logros = self.mantener_logros.active
        version_server = self.version_server.text
        incluir_server_ui = self.incluir_server_ui.active
        version_server_ui = self.version_server_ui.text

        if usar_script and not crear_bp:
            self.mensaje(
                "Incompatibilidad",
                "La Script API requiere un Behavior Pack activado.",
                tipo="warning"
            )
            return

        raiz = os.path.join(OUTPUT_DIR, nombre_carpeta)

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
                self.crear_bp(
                    raiz, nombre, descripcion, version, engine,
                    generar_uuid(), usar_script, mantener_logros,
                    version_server, incluir_server_ui, version_server_ui, autor
                )

            if crear_rp:
                self.crear_rp(raiz, nombre, descripcion, version, engine, generar_uuid(), autor)

            detalles = []
            if crear_bp:
                detalles.append("• BP / manifest.json")
                detalles.append(f"  - Autor: {autor}")
                detalles.append("  - Licencia: All Rights Reserved")
                if mantener_logros:
                    detalles.append("  - Metadata: product_type = addon")
                else:
                    detalles.append("  - Sin metadata product_type = addon")
                if usar_script:
                    detalles.append(f"• @minecraft/server: {version_server}")
                    if incluir_server_ui:
                        detalles.append(f"• @minecraft/server-ui: {version_server_ui}")
                    detalles.append("• BP / scripts / main.js")
            if crear_rp:
                detalles.append("• RP / manifest.json")
                detalles.append(f"  - Autor: {autor}")
                detalles.append("  - Licencia: All Rights Reserved")

            resultado = (
                "Archivos creados:\n" + "\n".join(detalles) +
                f"\n\nGuardado en:\n{raiz}"
            )
            self.mensaje("¡Addon Generado!", resultado, tipo="success")

        except Exception as error:
            self.mensaje("Error del sistema", f"No se pudo crear:\n{error}", tipo="error")


    # SELECTOR DE ARCHIVOS Y CARPETAS
    def _abrir_selector(self, titulo, modo, filtros, callback):
        modal = ModalView(size_hint=(0.96, 0.92), background="", background_color=(0, 0, 0, 0.78))
        panel = Tarjeta()
        panel.size_hint = (1, 1)

        etiqueta = Label(
            text=titulo, color=C_TEXT, bold=True, font_size="14sp",
            size_hint_y=None, height=dp(32), halign="left", valign="middle"
        )
        etiqueta.bind(size=etiqueta.setter("text_size"))
        panel.add_widget(etiqueta)

        ruta_inicial = "/storage/emulated/0"
        if not os.path.isdir(ruta_inicial):
            ruta_inicial = os.path.expanduser("~")
        selector = FileChooserListView(
            path=ruta_inicial, filters=filtros or [],
            dirselect=(modo == "carpeta"), multiselect=False, size_hint=(1, 1)
        )
        panel.add_widget(selector)

        fila = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
        cancelar = BotonRedondeado(text="CANCELAR", outlined=True, text_color=C_TEXT, size_hint_x=1)
        aceptar = BotonRedondeado(text="SELECCIONAR", size_hint_x=1)
        cancelar.bind(on_press=modal.dismiss)

        def confirmar(*args):
            if not selector.selection:
                self.mensaje("Sin selección", "Selecciona primero un archivo o una carpeta.", tipo="warning")
                return
            seleccion = selector.selection[0]
            if modo == "carpeta" and not os.path.isdir(seleccion):
                self.mensaje("Carpeta requerida", "Selecciona una carpeta.", tipo="warning")
                return
            if modo == "archivo" and not os.path.isfile(seleccion):
                self.mensaje("Archivo requerido", "Selecciona un archivo.", tipo="warning")
                return
            modal.dismiss()
            callback(seleccion)

        aceptar.bind(on_press=confirmar)
        fila.add_widget(cancelar)
        fila.add_widget(aceptar)
        panel.add_widget(fila)
        modal.add_widget(panel)
        modal.open()

    # GENERADOR DE ICONOS
    def seleccionar_imagen_icono(self, instancia):
        self._abrir_selector(
            "Selecciona la imagen para el icono", "archivo",
            ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp"],
            self._imagen_icono_seleccionada
        )

    def _imagen_icono_seleccionada(self, ruta):
        self.ruta_imagen_icono = ruta
        self.icono_origen_label.text = "Imagen: " + os.path.basename(ruta)

    def seleccionar_destino_icono(self, instancia):
        self._abrir_selector(
            "Selecciona la carpeta raíz del pack", "carpeta", [],
            self._destino_icono_seleccionado
        )

    def _destino_icono_seleccionado(self, ruta):
        self.ruta_destino_icono = ruta
        self.icono_destino_label.text = "Destino: " + ruta

    def generar_icono_pack(self, instancia):
        if not self.ruta_imagen_icono:
            self.mensaje("Falta la imagen", "Selecciona primero una imagen.", tipo="warning")
            return
        if not self.ruta_destino_icono or not os.path.isdir(self.ruta_destino_icono):
            self.mensaje("Falta la carpeta", "Selecciona la carpeta raíz del pack.", tipo="warning")
            return
        try:
            try:
                from PIL import Image, ImageOps
            except ImportError:
                raise RuntimeError("Falta Pillow. Instálalo en Pydroid 3 con: pip install pillow")

            destino = os.path.join(self.ruta_destino_icono, "pack_icon.png")
            with Image.open(self.ruta_imagen_icono) as imagen:
                imagen = ImageOps.exif_transpose(imagen).convert("RGBA")
                ancho, alto = imagen.size
                lado = min(ancho, alto)
                x = (ancho - lado) // 2
                y = (alto - lado) // 2
                imagen = imagen.crop((x, y, x + lado, y + lado))
                resampling = getattr(Image, "Resampling", Image)
                imagen = imagen.resize((256, 256), resampling.LANCZOS)
                imagen.save(destino, format="PNG", optimize=True)

            self.mensaje(
                "¡Icono generado!",
                "Se creó pack_icon.png de 256 × 256 píxeles en:\n" + destino,
                tipo="success"
            )
        except Exception as error:
            self.mensaje("No se pudo generar el icono", str(error), tipo="error")

    # REVISOR DE ADDONS
    def seleccionar_addon_archivo(self, instancia):
        self._abrir_selector(
            "Selecciona un .mcaddon, .mcpack o .zip", "archivo",
            ["*.mcaddon", "*.mcpack", "*.zip"], self.revisar_addon
        )

    def seleccionar_addon_carpeta(self, instancia):
        self._abrir_selector(
            "Selecciona la carpeta extraída del addon", "carpeta", [],
            self.revisar_addon
        )

    def revisar_addon(self, ruta):
        """Analiza estructura y referencias; nunca ejecuta scripts del addon."""
        errores = []
        avisos = []
        detalles = []
        manifests = []
        archivos = []
        scripts = {}

        try:
            if os.path.isfile(ruta):
                if not zipfile.is_zipfile(ruta):
                    raise ValueError("El archivo seleccionado no es un paquete ZIP válido.")
                with zipfile.ZipFile(ruta, "r") as paquete:
                    archivos = [n for n in paquete.namelist() if not n.endswith("/") and not n.startswith("__MACOSX/")]
                    for nombre in archivos:
                        if os.path.basename(nombre).lower() == "manifest.json":
                            try:
                                manifests.append((nombre, json.loads(paquete.read(nombre).decode("utf-8-sig"))))
                            except Exception as error:
                                errores.append(f"JSON inválido en {nombre}: {error}")
                    for nombre in archivos:
                        if nombre.lower().endswith(".js"):
                            scripts[nombre] = paquete.read(nombre).decode("utf-8-sig", errors="replace")
            elif os.path.isdir(ruta):
                for raiz, dirs, nombres in os.walk(ruta):
                    dirs[:] = [d for d in dirs if d not in [".git", "__pycache__"]]
                    for nombre in nombres:
                        archivo = os.path.join(raiz, nombre)
                        relativo = os.path.relpath(archivo, ruta).replace("\\", "/")
                        archivos.append(relativo)
                        if nombre.lower() == "manifest.json":
                            try:
                                with open(archivo, "r", encoding="utf-8-sig") as f:
                                    manifests.append((relativo, json.load(f)))
                            except Exception as error:
                                errores.append(f"JSON inválido en {relativo}: {error}")
                        elif nombre.lower().endswith(".js"):
                            try:
                                with open(archivo, "r", encoding="utf-8-sig", errors="replace") as f:
                                    scripts[relativo] = f.read()
                            except Exception:
                                pass
            else:
                raise ValueError("La ruta seleccionada no existe.")

            if not manifests:
                errores.append("No se encontró ningún manifest.json válido.")
            else:
                detalles.append(f"Manifests JSON válidos encontrados: {len(manifests)}.")

            uuids = {}
            uuids_paquete = set()
            dependencias_api = set()

            for nombre_manifest, manifest in manifests:
                if not isinstance(manifest, dict):
                    errores.append(f"{nombre_manifest}: el JSON raíz debe ser un objeto.")
                    continue
                header = manifest.get("header")
                modules = manifest.get("modules")
                if not isinstance(header, dict):
                    errores.append(f"{nombre_manifest}: falta header válido.")
                    continue
                if not header.get("name"):
                    errores.append(f"{nombre_manifest}: falta header.name.")
                if not header.get("uuid"):
                    errores.append(f"{nombre_manifest}: falta header.uuid.")
                else:
                    valor = str(header["uuid"]).lower()
                    try:
                        uuid.UUID(valor)
                        uuids_paquete.add(valor)
                        if valor in uuids:
                            errores.append(f"UUID duplicado {valor}: {uuids[valor]} y {nombre_manifest}.")
                        else:
                            uuids[valor] = nombre_manifest
                    except ValueError:
                        errores.append(f"{nombre_manifest}: UUID principal inválido.")

                if not isinstance(modules, list) or not modules:
                    errores.append(f"{nombre_manifest}: modules debe ser una lista no vacía.")
                    modules = []
                for indice, modulo in enumerate(modules):
                    if not isinstance(modulo, dict):
                        errores.append(f"{nombre_manifest}: módulo {indice + 1} inválido.")
                        continue
                    if not modulo.get("type"):
                        errores.append(f"{nombre_manifest}: módulo {indice + 1} sin type.")
                    mid = modulo.get("uuid")
                    if not mid:
                        errores.append(f"{nombre_manifest}: módulo {indice + 1} sin UUID.")
                    else:
                        valor = str(mid).lower()
                        try:
                            uuid.UUID(valor)
                            uuids_paquete.add(valor)
                            if valor in uuids:
                                errores.append(f"UUID duplicado {valor}: {uuids[valor]} y {nombre_manifest}.")
                            else:
                                uuids[valor] = nombre_manifest
                        except ValueError:
                            errores.append(f"{nombre_manifest}: UUID inválido en módulo {indice + 1}.")
                    if modulo.get("type") == "script":
                        entrada = modulo.get("entry")
                        if not entrada:
                            errores.append(f"{nombre_manifest}: módulo script sin entry.")
                        else:
                            entrada = str(entrada).replace("\\", "/")
                            if not any(a == entrada or a.endswith("/" + entrada) for a in archivos):
                                errores.append(f"No se encontró el archivo de entrada del script: {entrada}")

                deps = manifest.get("dependencies", [])
                if not isinstance(deps, list):
                    errores.append(f"{nombre_manifest}: dependencies debe ser una lista.")
                    deps = []
                for dep in deps:
                    if not isinstance(dep, dict):
                        errores.append(f"{nombre_manifest}: dependencia con formato inválido.")
                    elif dep.get("module_name"):
                        dependencias_api.add(str(dep["module_name"]))

            for nombre_manifest, manifest in manifests:
                deps = manifest.get("dependencies", [])
                if isinstance(deps, list):
                    for dep in deps:
                        if isinstance(dep, dict) and dep.get("uuid"):
                            valor = str(dep["uuid"]).lower()
                            if valor not in uuids_paquete:
                                avisos.append(
                                    f"{nombre_manifest}: dependencia UUID {dep['uuid']} no aparece en el paquete; "
                                    "podría ser externa."
                                )

            imports = set()
            patron = r"""(?:from|import)\s*["'](@minecraft/[^"']+)["']"""
            for contenido_js in scripts.values():
                imports.update(re.findall(patron, contenido_js))
            for modulo_api in sorted(imports):
                if modulo_api not in dependencias_api:
                    avisos.append(
                        f"El código importa {modulo_api}, pero no está declarado en dependencies."
                    )

            if not any(os.path.basename(a).lower() == "pack_icon.png" for a in archivos):
                avisos.append("No se encontró pack_icon.png. El icono es opcional, pero recomendable.")
            detalles.append(f"Archivos totales: {len(archivos)}.")
            detalles.append(f"Archivos JavaScript: {len(scripts)}.")

            lineas = [
                "INFORME DE REVISIÓN",
                os.path.basename(os.path.normpath(ruta)),
                "",
                f"Manifests válidos: {len(manifests)}",
                f"Errores: {len(errores)}",
                f"Advertencias: {len(avisos)}",
                "",
                "ERRORES"
            ]
            lineas.extend(errores or ["No se detectaron errores estructurales."])
            lineas.extend(["", "ADVERTENCIAS"])
            lineas.extend(avisos or ["Sin advertencias."])
            lineas.extend(["", "DETALLES"])
            lineas.extend(detalles)
            lineas.extend([
                "",
                "NOTA: esta revisión comprueba estructura y referencias básicas. "
                "No ejecuta scripts ni garantiza que el addon funcione dentro del juego."
            ])
            self._mostrar_informe_revision("\n".join(lineas))
        except Exception as error:
            self.mensaje("No se pudo revisar el addon", str(error), tipo="error")

    def _mostrar_informe_revision(self, informe):
        modal = ModalView(size_hint=(0.94, 0.88), background="", background_color=(0, 0, 0, 0.78))
        panel = Tarjeta()
        panel.size_hint = (1, 1)
        titulo = Label(
            text="INFORME DEL ADDON", color=C_PRIMARY, bold=True, font_size="16sp",
            size_hint_y=None, height=dp(30), halign="left", valign="middle"
        )
        titulo.bind(size=titulo.setter("text_size"))
        panel.add_widget(titulo)

        scroll = ScrollView()
        texto = Label(
            text=informe, color=C_TEXT, font_size="12sp",
            halign="left", valign="top", size_hint_y=None
        )
        texto.bind(
            width=lambda instancia, ancho: setattr(instancia, "text_size", (ancho, None)),
            texture_size=lambda instancia, tam: setattr(instancia, "height", tam[1])
        )
        scroll.add_widget(texto)
        panel.add_widget(scroll)

        copiar = BotonRedondeado(
            text="COPIAR INFORME", outlined=True, text_color=C_TEXT,
            size_hint_y=None, height=dp(42)
        )
        copiar.bind(on_press=lambda *args: Clipboard.copy(informe))
        cerrar = BotonRedondeado(text="CERRAR", size_hint_y=None, height=dp(42))
        cerrar.bind(on_press=modal.dismiss)
        panel.add_widget(copiar)
        panel.add_widget(cerrar)
        modal.add_widget(panel)
        modal.open()

    def abrir_actualizador_manifest(self, instancia=None):
        """Abre el editor del manifest en una ventana independiente."""
        modal = ModalView(
            size_hint=(0.97, 0.94),
            background="",
            background_color=(0, 0, 0, 0.82)
        )
        panel = Tarjeta()
        panel.size_hint = (1, 1)
        panel.padding = dp(14)
        panel.spacing = dp(9)

        titulo = Label(
            text="ACTUALIZADOR DE MANIFEST",
            color=C_PRIMARY, bold=True, font_size="16sp",
            size_hint_y=None, height=dp(32),
            halign="left", valign="middle"
        )
        titulo.bind(size=titulo.setter("text_size"))
        panel.add_widget(titulo)

        scroll = ScrollView(do_scroll_x=False)
        contenido_modal = BoxLayout(
            orientation="vertical", spacing=dp(9),
            size_hint_y=None, padding=[0, dp(2), 0, dp(8)]
        )
        contenido_modal.bind(minimum_height=contenido_modal.setter("height"))

        descripcion = Label(
            text="Pega el JSON completo. Solo se modificarán los campos que actives; lo demás se conservará.",
            color=C_TEXT_MUTED, font_size="11sp",
            halign="left", valign="top",
            size_hint_y=None, height=dp(38)
        )
        descripcion.bind(size=descripcion.setter("text_size"))
        contenido_modal.add_widget(descripcion)

        texto_manifest_previo = getattr(self, "manifest_pegado", None)
        texto_manifest_previo = texto_manifest_previo.text if texto_manifest_previo is not None else ""
        self.manifest_pegado = TextInput(
            text=texto_manifest_previo,
            hint_text="Pega aquí el contenido de manifest.json...",
            hint_text_color=(0.4, 0.45, 0.55, 1),
            foreground_color=C_TEXT,
            cursor_color=C_PRIMARY,
            selection_color=(0.18, 0.80, 0.44, 0.3),
            background_normal="", background_active="",
            background_color=C_INPUT,
            multiline=True, font_size="12sp",
            padding=[dp(12), dp(12), dp(12), dp(12)],
            size_hint_y=None, height=dp(180)
        )
        contenido_modal.add_widget(self.manifest_pegado)

        subtitulo = Label(
            text="METADATA OPCIONAL",
            color=C_PRIMARY, bold=True, font_size="12sp",
            halign="left", valign="middle",
            size_hint_y=None, height=dp(26)
        )
        subtitulo.bind(size=subtitulo.setter("text_size"))
        contenido_modal.add_widget(subtitulo)

        def agregar_switch(contenedor, atributo, texto, activo=False):
            fila = BoxLayout(
                orientation="horizontal", spacing=dp(8),
                size_hint_y=None, height=dp(42)
            )
            etiqueta = Label(
                text=texto, color=C_TEXT, font_size="12sp",
                halign="left", valign="middle"
            )
            etiqueta.bind(size=etiqueta.setter("text_size"))
            interruptor = Switch(active=activo, size_hint_x=None, width=dp(58))
            interruptor.bind(active=lambda *a: self.gestor_sonidos.reproducir("toggle"))
            setattr(self, atributo, interruptor)
            fila.add_widget(etiqueta)
            fila.add_widget(interruptor)
            contenedor.add_widget(fila)
            return interruptor

        agregar_switch(contenido_modal, "actualizar_product_type_switch",
                       "Añadir metadata: product_type = addon", False)
        agregar_switch(contenido_modal, "actualizar_autor_switch",
                       "Añadir / actualizar autor", False)
        self.actualizar_autor_campo = CampoModerno(
            "Autor", "Ej. Edercraft", "Edercraft"
        )
        contenido_modal.add_widget(self.actualizar_autor_campo)

        agregar_switch(contenido_modal, "actualizar_licencia_switch",
                       "Añadir / actualizar licencia", False)
        licencia = Label(
            text="Licencia que se aplicará: All Rights Reserved",
            color=C_TEXT_MUTED, font_size="11sp",
            halign="left", valign="middle",
            size_hint_y=None, height=dp(24)
        )
        licencia.bind(size=licencia.setter("text_size"))
        contenido_modal.add_widget(licencia)

        subtitulo_edicion = Label(
            text="DATOS DEL MANIFEST QUE QUIERES CAMBIAR",
            color=C_PRIMARY, bold=True, font_size="12sp",
            halign="left", valign="middle",
            size_hint_y=None, height=dp(28)
        )
        subtitulo_edicion.bind(size=subtitulo_edicion.setter("text_size"))
        contenido_modal.add_widget(subtitulo_edicion)

        def agregar_opcion_manifest(atributo_switch, titulo_campo, atributo_campo,
                                    placeholder, valor_inicial=""):
            fila = BoxLayout(
                orientation="horizontal", size_hint_y=None,
                height=dp(42), spacing=dp(8)
            )
            etiqueta = Label(
                text=titulo_campo, color=C_TEXT, font_size="12sp",
                halign="left", valign="middle"
            )
            etiqueta.bind(size=etiqueta.setter("text_size"))
            interruptor = Switch(active=False, size_hint_x=None, width=dp(58))
            interruptor.bind(active=lambda *a: self.gestor_sonidos.reproducir("toggle"))
            setattr(self, atributo_switch, interruptor)
            fila.add_widget(etiqueta)
            fila.add_widget(interruptor)
            contenido_modal.add_widget(fila)
            campo = CampoModerno(titulo_campo, placeholder, valor_inicial)
            setattr(self, atributo_campo, campo)
            contenido_modal.add_widget(campo)

        agregar_opcion_manifest("actualizar_nombre_switch", "Cambiar nombre",
                                 "actualizar_nombre_campo", "Nuevo nombre...")
        agregar_opcion_manifest("actualizar_uuid_switch", "Cambiar UUID principal",
                                 "actualizar_uuid_campo", "UUID nuevo (vacío = generar)")
        agregar_opcion_manifest("actualizar_descripcion_switch", "Cambiar descripción",
                                 "actualizar_descripcion_campo", "Nueva descripción...")
        agregar_opcion_manifest("actualizar_version_switch", "Cambiar versión del paquete",
                                 "actualizar_version_campo", "Ej. 1.1.0")
        agregar_opcion_manifest("actualizar_engine_switch", "Cambiar versión mínima de Minecraft",
                                 "actualizar_engine_campo", "Ej. 1.21.0")

        fila_modulos = BoxLayout(
            orientation="horizontal", size_hint_y=None,
            height=dp(44), spacing=dp(8)
        )
        etiqueta_modulos = Label(
            text="Regenerar UUID de los módulos", color=C_TEXT,
            font_size="12sp", halign="left", valign="middle"
        )
        etiqueta_modulos.bind(size=etiqueta_modulos.setter("text_size"))
        self.regenerar_uuids_modulos_switch = Switch(
            active=False, size_hint_x=None, width=dp(58)
        )
        self.regenerar_uuids_modulos_switch.bind(
            active=lambda *a: self.gestor_sonidos.reproducir("toggle")
        )
        fila_modulos.add_widget(etiqueta_modulos)
        fila_modulos.add_widget(self.regenerar_uuids_modulos_switch)
        contenido_modal.add_widget(fila_modulos)

        scroll.add_widget(contenido_modal)
        panel.add_widget(scroll)

        fila_botones = BoxLayout(
            orientation="horizontal", size_hint_y=None,
            height=dp(46), spacing=dp(7)
        )
        btn_actualizar = BotonRedondeado(
            text="ACTUALIZAR Y GUARDAR", font_size="11sp",
            size_hint_x=1
        )
        btn_actualizar.bind(on_press=self.actualizar_manifest_pegado)
        btn_copiar = BotonRedondeado(
            text="COPIAR JSON", outlined=True, text_color=C_TEXT,
            font_size="11sp", size_hint_x=0.85
        )
        btn_copiar.bind(on_press=self.copiar_manifest_actualizado)
        btn_cerrar = BotonRedondeado(
            text="CERRAR", outlined=True, text_color=C_TEXT,
            font_size="11sp", size_hint_x=0.65
        )
        btn_cerrar.bind(on_press=modal.dismiss)
        fila_botones.add_widget(btn_actualizar)
        fila_botones.add_widget(btn_copiar)
        fila_botones.add_widget(btn_cerrar)
        panel.add_widget(fila_botones)
        modal.add_widget(panel)
        self.modal_actualizar_manifest = modal
        modal.open()

    def actualizar_manifest_pegado(self, instancia):
        """Actualiza solo los campos elegidos y conserva el resto del JSON."""
        contenido = self.manifest_pegado.text.strip()
        if not contenido:
            self.mensaje("Manifest vacío", "Pega primero el JSON completo de tu manifest.json.", tipo="warning")
            return

        try:
            manifest = json.loads(contenido)
            if not isinstance(manifest, dict):
                raise ValueError("El contenido debe ser un objeto JSON.")
            if not isinstance(manifest.get("header"), dict):
                raise ValueError("No se encontró la sección 'header'.")
            if not isinstance(manifest.get("modules"), list):
                raise ValueError("No se encontró una lista válida de 'modules'.")

            header = manifest["header"]
            if not header.get("name") or not header.get("uuid"):
                raise ValueError("El manifest debe contener header.name y header.uuid.")

            cambios = []
            metadata = manifest.get("metadata")
            opciones_metadata = (
                self.actualizar_product_type_switch.active
                or self.actualizar_autor_switch.active
                or self.actualizar_licencia_switch.active
            )
            if opciones_metadata:
                if metadata is None:
                    metadata = {}
                if not isinstance(metadata, dict):
                    raise ValueError("La sección 'metadata' existe, pero no es un objeto JSON válido.")

                if self.actualizar_product_type_switch.active:
                    metadata["product_type"] = "addon"
                    cambios.append("metadata.product_type = addon")

                if self.actualizar_autor_switch.active:
                    autor = self.actualizar_autor_campo.text.strip()
                    if not autor:
                        raise ValueError("Escribe el autor o desactiva la opción de autor.")
                    metadata["authors"] = [autor]
                    cambios.append("autor")

                if self.actualizar_licencia_switch.active:
                    metadata["license"] = "All Rights Reserved"
                    cambios.append("licencia All Rights Reserved")

                manifest["metadata"] = metadata

            if self.actualizar_nombre_switch.active:
                nuevo = self.actualizar_nombre_campo.text.strip()
                if not nuevo:
                    raise ValueError("Escribe el nuevo nombre del manifest.")
                header["name"] = nuevo
                cambios.append("nombre")

            if self.actualizar_uuid_switch.active:
                nuevo = self.actualizar_uuid_campo.text.strip() or generar_uuid()
                try:
                    nuevo = str(uuid.UUID(nuevo))
                except (ValueError, AttributeError):
                    raise ValueError("El UUID principal no es válido. Usa el formato XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX.")
                header["uuid"] = nuevo
                cambios.append("UUID principal")

            if self.actualizar_descripcion_switch.active:
                nuevo = self.actualizar_descripcion_campo.text.strip()
                if not nuevo:
                    raise ValueError("Escribe la nueva descripción.")
                header["description"] = nuevo
                cambios.append("descripción")

            if self.actualizar_version_switch.active:
                nuevo = self.actualizar_version_campo.text.strip()
                if not nuevo:
                    raise ValueError("Escribe la nueva versión del paquete.")
                header["version"] = convertir_version(nuevo)
                cambios.append("versión")

            if self.actualizar_engine_switch.active:
                nuevo = self.actualizar_engine_campo.text.strip()
                if not nuevo:
                    raise ValueError("Escribe la versión mínima de Minecraft.")
                header["min_engine_version"] = convertir_version(nuevo)
                cambios.append("versión mínima de Minecraft")

            if self.regenerar_uuids_modulos_switch.active:
                if not manifest["modules"]:
                    raise ValueError("Este manifest no contiene módulos para regenerar sus UUID.")
                for indice, modulo in enumerate(manifest["modules"]):
                    if not isinstance(modulo, dict):
                        raise ValueError(f"El módulo {indice + 1} no tiene un formato válido.")
                    modulo["uuid"] = generar_uuid()
                cambios.append("UUID de módulos")

            if not cambios:
                raise ValueError("No seleccionaste ningún cambio. Activa al menos una opción.")

            json_actualizado = json.dumps(manifest, indent=4, ensure_ascii=False)
            json.loads(json_actualizado)

            carpeta_base = os.path.join(OUTPUT_DIR, "Manifest_Actualizado")
            carpeta = carpeta_base
            contador = 2
            while os.path.exists(carpeta):
                carpeta = f"{carpeta_base}_{contador}"
                contador += 1
            os.makedirs(carpeta, exist_ok=False)

            ruta_salida = os.path.join(carpeta, "manifest.json")
            with open(ruta_salida, "w", encoding="utf-8") as archivo:
                archivo.write(json_actualizado)

            self.manifest_actualizado_json = json_actualizado
            self.manifest_pegado.text = json_actualizado
            self.mensaje(
                "¡Manifest actualizado!",
                "Se modificaron: " + ", ".join(cambios) + ".\n"
                "Los demás datos del manifest se conservaron.\n\n"
                f"Guardado en:\n{ruta_salida}",
                tipo="success"
            )
        except json.JSONDecodeError as error:
            self.mensaje(
                "JSON inválido",
                f"Revisa la sintaxis del manifest.\nLínea {error.lineno}, columna {error.colno}: {error.msg}",
                tipo="error"
            )
        except Exception as error:
            self.mensaje("No se pudo actualizar", str(error), tipo="error")

    def copiar_manifest_actualizado(self, instancia):
        texto = self.manifest_actualizado_json or self.manifest_pegado.text.strip()
        if not texto:
            self.mensaje("Nada que copiar", "Primero pega y actualiza un manifest.", tipo="warning")
            return
        try:
            Clipboard.copy(texto)
            self.mensaje("JSON copiado", "El manifest está en el portapapeles.", tipo="success")
        except Exception as error:
            self.mensaje("No se pudo copiar", str(error), tipo="error")

    def limpiar(self, instancia):
        self.nombre.text = ""
        self.carpeta.text = ""
        self.descripcion.text = ""
        self.autor.text = "Edercraft"
        self.version.text = "1.0.0"
        self.engine.text = "1.21.0"
        self.script.active = True
        self.version_server.text = "2.11.0"
        self.incluir_server_ui.active = False
        self.version_server_ui.text = "2.3.0"
        self.mantener_logros.active = True

        # Restablecer también los datos del actualizador, incluso si su ventana nunca se abrió.
        if hasattr(self, "manifest_pegado"):
            self.manifest_pegado.text = ""
        self.manifest_actualizado_json = None
        for nombre in (
            "actualizar_product_type_switch", "actualizar_autor_switch",
            "actualizar_licencia_switch", "actualizar_nombre_switch",
            "actualizar_uuid_switch", "actualizar_descripcion_switch",
            "actualizar_version_switch", "actualizar_engine_switch",
            "regenerar_uuids_modulos_switch"
        ):
            control = getattr(self, nombre, None)
            if control is not None:
                control.active = False
        for nombre in (
            "actualizar_autor_campo", "actualizar_nombre_campo",
            "actualizar_uuid_campo", "actualizar_descripcion_campo",
            "actualizar_version_campo", "actualizar_engine_campo"
        ):
            campo = getattr(self, nombre, None)
            if campo is not None:
                campo.input.text = ""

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
