// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

import {html} from '//resources/lit/v3_0/lit.rollup.js';

import type {WrenThemeElement} from './wren_theme.js';

export function getHtml(this: WrenThemeElement) {
  return html`<!--_html_template_start_-->
<div id="enabledRow" class="row">
  <div class="row-text">
    <div>Use a custom theme</div>
    <div class="secondary">Your own window colours</div>
  </div>
  <cr-toggle id="enabledToggle" title="Use a custom theme"
      ?checked="${this.isEnabled_()}" @change="${this.onEnabledChange_}">
  </cr-toggle>
</div>
<div id="presets" ?inert="${!this.isEnabled_()}" ?dimmed="${!this.isEnabled_()}">
  ${this.themes_.map(theme => html`
    <button class="preset" data-theme="${theme.name}"
        aria-pressed="${this.isActive_(theme)}"
        @click="${this.onThemeClick_}" title="${theme.name}">
      <span class="preset-swatch" aria-hidden="true"
          style="background:${this.shown_(theme).background}">
        <span class="preset-dot"
            style="background:${this.shown_(theme).highlight}">
        </span>
        <span class="preset-dot"
            style="background:${this.shown_(theme).accent}">
        </span>
      </span>
      <span class="preset-name">${theme.name}</span>
    </button>
  `)}
</div>
<div id="colors" ?inert="${!this.isEnabled_()}" ?dimmed="${!this.isEnabled_()}">
  ${this.colors_.map(item => html`
    <label class="color">
      <input type="color" data-pref="${item.pref}"
          .value="${this.color_(item.pref)}"
          @change="${this.onColorChange_}">
      <span>${item.label}</span>
    </label>
  `)}
</div>
<label id="corners" class="row">
  <span class="row-text">Corner rounding</span>
  <input type="range" min="0" max="12" .value="${String(this.cornerRadius_())}"
      @change="${this.onCornerChange_}" aria-label="Corner rounding">
</label>
<cr-button id="moreButton" @click="${this.onMoreClick_}">
  More theme settings
</cr-button>
<!--_html_template_end_-->`;
}
