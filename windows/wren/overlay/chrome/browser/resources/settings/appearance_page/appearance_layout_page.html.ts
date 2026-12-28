// Copyright 2026 The Helium Authors
// You can use, redistribute, and/or modify this source code under
// the terms of the GPL-3.0 license that can be found in the LICENSE file.

import {html} from '//resources/lit/v3_0/lit.rollup.js';

import type {SettingsAppearanceLayoutPageElement} from './appearance_layout_page.js';

export function getHtml(this: SettingsAppearanceLayoutPageElement) {
  // clang-format off
  return html`<!--_html_template_start_-->
<settings-section page-title="$i18n{layoutPageTitle}">
  <settings-radio-group id="browserLayout" is-horizontal
      pref-key="helium.browser.layout"
      group-aria-label="$i18n{browserLayout}">
    ${this.browserLayoutOptions_.map(item => html`
      <controlled-radio-button class="browser-layout-option"
          name="${item.value}" pref-key="helium.browser.layout"
          label="${item.name}" hide-label-text no-extension-indicator>
        <div class="browser-layout-preview ${item.preview}"
            aria-hidden="true">
          <div class="preview-tabs"><div></div><div></div><div></div></div>
          <div class="preview-toolbar"></div>
          <div class="preview-content"></div>
        </div>
        <div aria-hidden="true">${item.name}</div>
      </controlled-radio-button>
    `)}
  </settings-radio-group>
  ${this.tabStripUnificationEnabled_ ? html`
    <settings-toggle-button class="hr" id="tabScrollAutoShowOnOverflow"
        ?hidden="${this.showVerticalSettings_()}"
        pref-key="tab_scroll_buttons.pinned_to_tabstrip"
        label="$i18n{tabScrollAutoShowOnOverflow}">
    </settings-toggle-button>
  ` : ''}
  <settings-toggle-button class="hr"
      ?hidden="${!this.showVerticalSettings_()}"
      pref-key="helium.browser.vertical_right_aligned"
      label="$i18n{tabStripRightAlign}">
  </settings-toggle-button>
  <settings-toggle-button class="hr" disabled
      ?hidden="${!this.showVerticalTabsExpandOnHoverSetting_() ||
                 !this.isExpandOnHoverForcedByZenMode_()}"
      pref-key="synthetic.settings.helium.forced_expand_on_hover"
      label="$i18n{showVerticalTabsExpandOnHover}">
  </settings-toggle-button>
  <settings-toggle-button class="hr" id="showVerticalTabsExpandOnHover"
      ?hidden="${!this.showVerticalTabsExpandOnHoverSetting_() ||
                 this.isExpandOnHoverForcedByZenMode_()}"
      pref-key="vertical_tabs.expand_on_hover"
      label="$i18n{showVerticalTabsExpandOnHover}">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      ?hidden="${!this.showCenteredLocationBarSetting_()}"
      pref-key="helium.browser.centered_location_bar"
      label="$i18n{centeredLocationBar}">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="helium.browser.minimal_location_bar"
      label="$i18n{minimalLocationBar}">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="helium.browser.show_progress_bar"
      label="$i18n{showProgressBar}">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="wren.settings.own_window"
      label="Open settings in their own window">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="wren.new_tab.quick_bar"
      label="Open a quick bar for new tabs"
      sub-label="New tab shows a search bar over the page you're on, instead of the new tab page. What you pick opens in a new tab.">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="wren.link_preview"
      label="Preview links with Shift-click"
      sub-label="Opens the link in a panel over the page. Esc closes it.">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="wren.tabs.stacks"
      label="$i18n{wrenTabStacks}"
      sub-label="$i18n{wrenTabStacksSubLabel}">
  </settings-toggle-button>
  <settings-toggle-button class="hr"
      pref-key="helium.browser.zen_mode"
      label="$i18n{browserZenMode}"
      sub-label="$i18n{browserZenModeDescription}">
  </settings-toggle-button>
  <div class="list-frame indented-toggles"
      ?hidden="${!this.zenModePref_?.value}">
    <settings-toggle-button class="hr"
        pref-key="helium.browser.zen_mode_sidebar_pinned"
        ?hidden="${!this.showVerticalSettings_()}"
        label="$i18n{zenModePinSidebar}">
    </settings-toggle-button>
    <settings-toggle-button class="hr"
        pref-key="helium.browser.zen_mode_top_chrome_pinned"
        label="$i18n{zenModePinToolbar}">
    </settings-toggle-button>
  </div>
</settings-section>
<settings-section page-title="Theme">
  <div class="wren-theme">
    <div class="wren-theme-top">
      <div class="wren-picker">
        <div class="wren-theme-label">Wren themes</div>
        <div class="wren-row" role="group" aria-label="Wren themes">
          ${this.themes_.map(theme => html`
            <button class="wren-pill look" data-theme="${theme.name}"
                aria-pressed="${this.activeTheme_() === theme.name}"
                @click="${this.onThemeClick_}">
              ${this.themeDots_(theme).map(colour => html`
                <span class="wren-swatch" style="background:${colour}">
                </span>`)}
              ${theme.name}
            </button>`)}
        </div>

        <div class="wren-theme-label">Or make your own from a colour</div>
        <div class="wren-swatches" role="radiogroup"
            aria-label="Make your own from a colour">
          <button class="wren-dot system" role="radio" data-swatch="system"
              title="System colours" aria-label="System colours"
              aria-checked="${this.picked_() === 'system'}"
              @click="${this.onSwatchClick_}">
          </button>
          ${this.swatches_.map(item => html`
            <button class="wren-dot" role="radio" data-swatch="${item.name}"
                title="${item.name}" aria-label="${item.name}"
                aria-checked="${this.picked_() === item.name}"
                style="background:${item.hex}"
                @click="${this.onSwatchClick_}">
            </button>`)}
          <button class="wren-dot custom" role="radio" data-swatch="custom"
              title="Your own colours" aria-label="Your own colours"
              aria-checked="${this.picked_() === 'custom'}"
              @click="${this.onSwatchClick_}">
          </button>
        </div>
        <div class="wren-picked" aria-live="polite">${this.pickedLabel_()}</div>

        <div class="wren-theme-label">Light or dark</div>
        <div class="wren-row" role="group" aria-label="Light or dark">
          ${this.schemes_.map(item => html`
            <button class="wren-pill" data-scheme="${item.value}"
                title="${item.title}"
                aria-pressed="${this.scheme_() === item.value}"
                @click="${this.onSchemeClick_}">
              ${item.name}
            </button>`)}
        </div>

        ${this.picked_() === 'custom' ? html`
          <div class="wren-theme-label">Colours</div>
          <div class="wren-row">
            ${this.customStops_().map((colour, i) => html`
              <input class="wren-stop" type="color" data-index="${i}"
                  aria-label="Colour ${i + 1}" .value="${colour}"
                  @input="${this.onStopInput_}">`)}
            ${this.customStops_().length < 3 ? html`
              <button class="wren-pill" @click="${this.onAddStopClick_}">
                Add
              </button>` : ''}
            ${this.customStops_().length > 1 ? html`
              <button class="wren-pill" @click="${this.onRemoveStopClick_}">
                Remove
              </button>` : ''}
          </div>` : ''}

        ${this.stops_().length ? html`
          <div class="wren-theme-label">Direction</div>
          <div class="wren-row">
            ${this.angles_.map(angle => html`
              <button class="wren-pill dial" data-angle="${angle}"
                  aria-label="${angle} degrees"
                  aria-pressed="${this.themeNumber_(
                      'wren.theme.gradient_angle') === angle}"
                  @click="${this.onAngleClick_}">
                <span style="transform:rotate(${angle}deg)">↑</span>
              </button>`)}
          </div>
          <div class="wren-theme-label">Texture</div>
          <div class="wren-row">
            ${this.textures_.map(item => html`
              <button class="wren-pill" data-texture="${item.value}"
                  aria-pressed="${String(
                      this.themePrefs_['wren.theme.texture'] ?? '') ===
                      item.value}"
                  @click="${this.onTextureClick_}">
                ${item.name}
              </button>`)}
          </div>` : ''}
      </div>
      <div class="wren-window" aria-hidden="true"
          ?top="${!this.showVerticalSettings_()}"
          style="${this.previewStyle_()}">
        <if expr="is_macosx">
          <div class="lights"><i></i><i></i><i></i></div>
        </if>
        <div class="address"></div>
        <div class="tab active"></div>
        <div class="tab two"></div>
        <div class="tab three"></div>
        <div class="page"></div>
      </div>
    </div>
  </div>
  <label class="wren-range wren-corners hr">
    <span class="wren-theme-label">Corner rounding</span>
    <span>
      <span class="wren-corner-end">Sharp</span>
      <input type="range" min="0" max="12"
          data-pref="wren.theme.corner_radius"
          .value="${String(this.themeNumber_('wren.theme.corner_radius'))}"
          @change="${this.onThemeRangeChange_}">
      <span class="wren-corner-end">Rounded</span>
    </span>
  </label>
  <settings-toggle-button class="hr"
      pref-key="wren.theme.accent_from_page"
      label="Let sites tint the tab bar"
      sub-label="Uses the site's own colour, or the main colour of its icon. Needs a theme colour.">
  </settings-toggle-button>
  <details class="wren-fine hr">
    <summary>Fine-tune colours</summary>
    <div class="wren-theme">
      <div class="wren-picked">
        Setting a colour by hand replaces the gradient.
      </div>
      <div class="wren-theme-colors">
        ${this.themeColors_.map(item => html`
          <label class="wren-color">
            <span class="wren-theme-label">${item.label}</span>
            <span class="wren-color-input">
              <input type="color" data-pref="${item.pref}"
                  .value="${this.themeColor_(item.pref)}"
                  @input="${this.onThemeColorInput_}">
              <input type="text" data-pref="${item.pref}" spellcheck="false"
                  maxlength="7" .value="${this.themeColor_(item.pref)}"
                  @change="${this.onThemeColorChange_}">
            </span>
          </label>`)}
      </div>
      <div class="wren-theme-columns">
        <div>
          <div class="wren-theme-label">Colouring mode</div>
          ${[
            {value: 0, label: 'No accent colour'},
            {value: 1, label: 'Accent colour on tab bar'},
            {value: 2, label: 'Accent colour on address bar'},
            {value: 3, label: 'Unified'},
          ].map(mode => html`
            <label class="wren-radio">
              <input type="radio" name="wren-coloring-mode"
                  value="${mode.value}"
                  .checked="${this.themeNumber_('wren.theme.coloring_mode') ===
                              mode.value}"
                  @change="${this.onThemeModeChange_}">
              ${mode.label}
            </label>`)}
        </div>
        <div>
          <label class="wren-range">
            <span class="wren-theme-label">Limit accent colour saturation</span>
            <span>
              <input type="range" min="0" max="100"
                  data-pref="wren.theme.accent_saturation_limit"
                  .value="${String(this.themeNumber_(
                      'wren.theme.accent_saturation_limit'))}"
                  @change="${this.onThemeRangeChange_}">
              ${this.themeNumber_('wren.theme.accent_saturation_limit')} %
            </span>
          </label>
          <label class="wren-range">
            <span class="wren-theme-label">Colour contrast</span>
            <span>
              <input type="range" min="0" max="10"
                  data-pref="wren.theme.contrast"
                  .value="${String(this.themeNumber_('wren.theme.contrast'))}"
                  @change="${this.onThemeRangeChange_}">
              ${this.themeNumber_('wren.theme.contrast')}
            </span>
          </label>
        </div>
      </div>
    </div>
  </details>
  <settings-toggle-button class="hr"
      pref-key="wren.theme.incognito.enabled"
      label="Separate theme for incognito windows"
      sub-label="Incognito windows use these colours, so they're easy to tell apart.">
  </settings-toggle-button>
  <div class="wren-theme-colors"
      ?hidden="${!this.themePrefs_['wren.theme.incognito.enabled']}">
    ${this.incognitoColors_.map(item => html`
      <label class="wren-color">
        <span class="wren-theme-label">${item.label}</span>
        <span class="wren-color-input">
          <input type="color" data-pref="${item.pref}"
              .value="${this.themeColor_(item.pref)}"
              @input="${this.onThemeColorInput_}">
          <input type="text" data-pref="${item.pref}" spellcheck="false"
              maxlength="7" .value="${this.themeColor_(item.pref)}"
              @change="${this.onThemeColorChange_}">
        </span>
      </label>`)}
  </div>
</settings-section>
<!--_html_template_end_-->`;
  // clang-format on
}
