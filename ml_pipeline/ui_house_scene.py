"""Inline 3D illustration for the Melbourne prediction page."""
from pathlib import Path

import streamlit as st


SCENE_PATH = Path(__file__).parent / "static"

render = st.components.v2.component(
    "melbourne_house_scene",
    html="""
        <div class="model-stage">
            <canvas hidden tabindex="0" aria-label="Mô hình 3D nhà liền kề ở Melbourne"
                    aria-describedby="model-tip"></canvas>
            <img class="model-fallback" src="./app/static/melbourne-terrace-model.webp"
                 alt="Minh họa nhà liền kề kiểu Victorian ở Melbourne" width="1080" height="720">
        </div>
        <p id="model-tip" hidden>Kéo để xoay mô hình hoặc dùng phím mũi tên.</p>
    """,
    css="""
        :host { display: block; min-width: 0; }
        [hidden] { display: none !important; }
        .model-stage {
            position: relative;
            width: 100%;
            aspect-ratio: 1.55;
            max-height: 22rem;
            overflow: hidden;
            border-radius: .65rem;
        }
        canvas, .model-fallback {
            position: absolute;
            inset: 0;
            display: block;
            width: 100%;
            height: 100%;
        }
        canvas { cursor: grab; touch-action: pan-y pinch-zoom; }
        canvas:active { cursor: grabbing; }
        canvas:focus-visible { outline: 2px solid #efcc91; outline-offset: -2px; }
        .model-fallback { object-fit: contain; }
        #model-tip {
            margin: .35rem 0 0;
            color: #e4ebdf;
            font: normal .78rem/1.45 system-ui, sans-serif;
            text-align: center;
            overflow-wrap: anywhere;
        }
    """,
    js=(SCENE_PATH / "house-scene.js").read_text(encoding="utf-8"),
)
