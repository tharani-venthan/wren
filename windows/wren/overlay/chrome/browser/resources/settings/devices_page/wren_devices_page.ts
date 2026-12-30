// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: "Sync & devices". Connects Dropbox, shows the 12 words, and lists the
// person's devices with the tabs that are open on them.

import 'chrome://resources/cr_elements/cr_button/cr_button.js';
import 'chrome://resources/cr_elements/cr_icon/cr_icon.js';
import 'chrome://resources/cr_elements/cr_input/cr_input.js';
import 'chrome://resources/cr_elements/cr_textarea/cr_textarea.js';
import 'chrome://resources/cr_elements/icons.html.js';
import '../icons.html.js';
import '../settings_page/settings_section.js';

import {CrLitElement} from '//resources/lit/v3_0/lit.rollup.js';
import type {PropertyValues} from '//resources/lit/v3_0/lit.rollup.js';
import {WebUiListenerMixinLit} from 'chrome://resources/cr_elements/web_ui_listener_mixin_lit.js';

import {getSearchManager} from '../search_settings.js';
import type {SettingsPlugin} from '../settings_main/settings_plugin.js';

import {getCss} from './wren_devices_page.css.js';
import {getHtml} from './wren_devices_page.html.js';
import type {Device, SyncState, WrenDevicesProxy} from './wren_devices_proxy.js';
import {WrenDevicesProxyImpl} from './wren_devices_proxy.js';

const PROBLEMS: Record<string, string> = {
  busy: 'Dropbox asked Wren to slow down. It tries again by itself.',
  failed: 'Dropbox had a problem. Wren tries again by itself.',
  full: 'Your Dropbox is full. Make some room and Wren carries on.',
  locked:
      'This device can\'t open its saved sign-in any more. Connect again and ' +
      'type your 12 words.',
  offline: 'Wren can\'t reach Dropbox. It tries again by itself.',
  removed: 'This device was removed on another device, so it stopped syncing.',
};

const EMPTY_STATE: SyncState = {
  available: true,
  busy: false,
  devices: [],
  problem: '',
  stage: 'off',
};

const WrenDevicesPageElementBase = WebUiListenerMixinLit(CrLitElement);

export class WrenDevicesPageElement extends WrenDevicesPageElementBase
    implements SettingsPlugin {
  static get is() {
    return 'wren-devices-page';
  }

  static override get styles() {
    return getCss();
  }

  override render() {
    return getHtml.bind(this)();
  }

  static override get properties() {
    return {
      code_: {type: Array},
      copied_: {type: Boolean},
      newName_: {type: String},
      now_: {type: Number},
      open_: {type: String},
      removing_: {type: String},
      renaming_: {type: String},
      state_: {type: Object},
      stopping_: {type: Boolean},
      typedWords_: {type: String},
      words_: {type: Array},
      wordsAreWrong_: {type: Boolean},
    };
  }

  protected accessor code_: string[] = [];
  protected accessor copied_: boolean = false;
  protected accessor newName_: string = '';
  protected accessor now_: number = Date.now();
  protected accessor open_: string = '';
  protected accessor removing_: string = '';
  protected accessor renaming_: string = '';
  protected accessor state_: SyncState = EMPTY_STATE;
  protected accessor stopping_: boolean = false;
  protected accessor typedWords_: string = '';
  protected accessor words_: string[] = [];
  protected accessor wordsAreWrong_: boolean = false;

  private proxy_: WrenDevicesProxy = WrenDevicesProxyImpl.getInstance();
  private clock_: number|null = null;

  override connectedCallback() {
    super.connectedCallback();
    this.addWebUiListener(
        'wren-sync-changed', (state: SyncState) => this.onState_(state));
    this.proxy_.getState().then(state => {
      this.onState_(state);
      // Whoever opens this page wants to see the latest.
      if (state.stage === 'on') {
        this.proxy_.syncNow();
      }
    });
    this.clock_ = setInterval(() => {
      this.now_ = Date.now();
    }, 30000);
  }

  override disconnectedCallback() {
    super.disconnectedCallback();
    if (this.clock_ !== null) {
      clearInterval(this.clock_);
      this.clock_ = null;
    }
  }

  override updated(changedProperties: PropertyValues<this>) {
    super.updated(changedProperties);
    const changedPrivateProperties =
        changedProperties as Map<PropertyKey, unknown>;
    if (changedPrivateProperties.has('code_') && this.code_.length) {
      this.drawCode_();
    }
    if (changedPrivateProperties.has('renaming_') && this.renaming_) {
      this.shadowRoot.querySelector('cr-input')?.focus();
    }
  }

  private onState_(state: SyncState) {
    if (state.stage !== this.state_.stage) {
      this.copied_ = false;
      this.stopping_ = false;
      this.typedWords_ = '';
      this.wordsAreWrong_ = false;
      this.words_ = [];
      this.code_ = [];
    }
    this.now_ = Date.now();
    this.state_ = state;
  }

  // The code is drawn a pixel per square, with the empty edge that cameras
  // need, and made bigger by the style.
  private drawCode_() {
    const canvas = this.shadowRoot.querySelector('canvas');
    const context = canvas?.getContext('2d');
    if (!canvas || !context) {
      return;
    }
    const edge = 3;
    const size = this.code_.length + edge * 2;
    canvas.width = size;
    canvas.height = size;
    context.fillStyle = 'white';
    context.fillRect(0, 0, size, size);
    context.fillStyle = 'black';
    this.code_.forEach((row, y) => {
      for (let x = 0; x < row.length; x++) {
        if (row[x] === '1') {
          context.fillRect(x + edge, y + edge, 1, 1);
        }
      }
    });
  }

  private ago_(when: number): string {
    const minutes = Math.floor((this.now_ - when) / 60000);
    if (minutes < 1) {
      return 'just now';
    }
    const format = new Intl.RelativeTimeFormat('en', {numeric: 'auto'});
    if (minutes < 60) {
      return format.format(-minutes, 'minute');
    }
    const hours = Math.floor(minutes / 60);
    return hours < 24 ? format.format(-hours, 'hour') :
                        format.format(-Math.floor(hours / 24), 'day');
  }

  protected getStatus_(): string {
    if (this.state_.busy) {
      return 'Syncing…';
    }
    return this.state_.lastSync ?
        `Up to date · ${this.ago_(this.state_.lastSync)}` :
        'Not synced yet';
  }

  protected getProblem_(): string {
    return PROBLEMS[this.state_.problem] || '';
  }

  protected getIcon_(device: Device): string {
    return device.type === 'android' ? 'settings:smartphone' : 'cr:computer';
  }

  protected countTabs_(device: Device): number {
    return device.windows.reduce(
        (count, window) => count + window.tabs.length, 0);
  }

  protected getDetail_(device: Device): string {
    const names: Record<string, string> =
        {android: 'Android', linux: 'Linux', mac: 'Mac', windows: 'Windows'};
    const parts = [names[device.type] || 'Device'];
    if (device.lastSync) {
      parts.push(`synced ${this.ago_(device.lastSync)}`);
    }
    const tabs = this.countTabs_(device);
    if (tabs && !device.isThis) {
      parts.push(tabs === 1 ? '1 open tab' : `${tabs} open tabs`);
    }
    return parts.join(' · ');
  }

  protected onConnectClick_() {
    this.proxy_.connect();
  }

  protected onCancelClick_() {
    this.proxy_.cancel();
  }

  protected onWordsKeptClick_() {
    this.proxy_.wordsKept();
  }

  protected async onCopyWordsClick_() {
    await navigator.clipboard.writeText((this.state_.words || []).join(' '));
    this.copied_ = true;
  }

  protected onTypedWordsValueChanged_(e: CustomEvent<{value: string}>) {
    this.typedWords_ = e.detail.value;
    this.wordsAreWrong_ = false;
  }

  protected async onUseWordsClick_() {
    this.wordsAreWrong_ = !await this.proxy_.useWords(this.typedWords_);
  }

  protected onSyncNowClick_() {
    this.proxy_.syncNow();
  }

  private idOf_(e: Event): string {
    return (e.currentTarget as HTMLElement).dataset['id'] || '';
  }

  protected onShowTabsClick_(e: Event) {
    const id = this.idOf_(e);
    this.open_ = this.open_ === id ? '' : id;
  }

  protected onRenameClick_(e: Event) {
    const id = this.idOf_(e);
    this.newName_ =
        this.state_.devices.find(device => device.id === id)?.name || '';
    this.renaming_ = id;
  }

  protected onNewNameValueChanged_(e: CustomEvent<{value: string}>) {
    this.newName_ = e.detail.value;
  }

  protected onNameKeydown_(e: KeyboardEvent) {
    if (e.key === 'Enter' && this.newName_.trim()) {
      this.onSaveNameClick_();
    } else if (e.key === 'Escape') {
      this.renaming_ = '';
    }
  }

  protected onSaveNameClick_() {
    this.proxy_.rename(this.renaming_, this.newName_.trim());
    this.renaming_ = '';
  }

  protected onRemoveClick_(e: Event) {
    const id = this.idOf_(e);
    if (this.removing_ !== id) {
      this.removing_ = id;
      return;
    }
    this.removing_ = '';
    this.proxy_.remove(id);
  }

  protected onOpenAllClick_(e: Event) {
    const {id, window} = (e.currentTarget as HTMLElement).dataset;
    const tabs = this.state_.devices.find(device => device.id === id)
                     ?.windows[Number(window)]
                     ?.tabs;
    this.proxy_.openTabs((tabs || []).map(tab => tab.u));
  }

  protected onTabClick_(e: Event) {
    const address = (e.currentTarget as HTMLElement).dataset['address'];
    if (address) {
      this.proxy_.openTabs([address]);
    }
  }

  protected async onShowWordsClick_() {
    if (this.words_.length) {
      this.words_ = [];
      this.code_ = [];
      return;
    }
    const {words, code} = await this.proxy_.getWords();
    this.words_ = words;
    this.code_ = code;
  }

  protected onDisconnectClick_() {
    if (!this.stopping_) {
      this.stopping_ = true;
      return;
    }
    this.stopping_ = false;
    this.proxy_.disconnect();
  }

  // SettingsPlugin implementation
  async searchContents(query: string) {
    const searchRequest = await getSearchManager().search(query, this);
    return searchRequest.getSearchResult();
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'wren-devices-page': WrenDevicesPageElement;
  }
}

customElements.define(WrenDevicesPageElement.is, WrenDevicesPageElement);
