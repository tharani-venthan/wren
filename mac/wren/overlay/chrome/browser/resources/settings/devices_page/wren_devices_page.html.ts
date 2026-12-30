// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

import {html} from '//resources/lit/v3_0/lit.rollup.js';

import type {WrenDevicesPageElement} from './wren_devices_page.js';

export function getHtml(this: WrenDevicesPageElement) {
  // clang-format off
  return html`<!--_html_template_start_-->
<settings-section page-title="Sync &amp; devices">
  ${this.state_.stage === 'off' ? html`
    <div class="step" id="off">
      <h3>Your Wren, the same on every device</h3>
      <ul class="points">
        <li><span aria-hidden="true">🔖</span>Bookmarks and new tab sections</li>
        <li><span aria-hidden="true">📌</span>Pinned tabs</li>
        <li><span aria-hidden="true">🎨</span>Theme and layout, on Mac and Windows</li>
        <li><span aria-hidden="true">📑</span>See what's open on your other devices</li>
      </ul>
      <p>It uses your own Dropbox; a free one is enough. Everything is locked
        before it leaves this device, so Dropbox can't read it.</p>
      <div class="buttons">
        <cr-button id="connect" class="action-button"
            @click="${this.onConnectClick_}">Connect Dropbox</cr-button>
      </div>
    </div>
  ` : ''}
  ${this.state_.stage === 'connecting' ? html`
    <div class="step" id="connecting">
      <h3>Connecting…</h3>
      <p>If a Dropbox tab opened, say yes there. You'll come back here by
        yourself.</p>
      <div class="buttons">
        <cr-button id="cancel" @click="${this.onCancelClick_}">Cancel</cr-button>
      </div>
    </div>
  ` : ''}
  ${this.state_.stage === 'new_words' ? html`
    <div class="step" id="newWords">
      <h3>Keep these 12 words</h3>
      <p>They open your synced data on your next device. If you lose them and
        all your devices, nobody can get the data back, not even Wren.</p>
      <ol class="words">
        ${(this.state_.words || []).map((word, index) => html`
          <li><span class="number">${index + 1}</span>${word}</li>
        `)}
      </ol>
      <div class="buttons">
        <cr-button id="wordsKept" class="action-button"
            @click="${this.onWordsKeptClick_}">I've saved them</cr-button>
        <cr-button id="copyWords" @click="${this.onCopyWordsClick_}">
          ${this.copied_ ? 'Copied' : 'Copy'}
        </cr-button>
        <cr-button @click="${this.onCancelClick_}">Cancel</cr-button>
      </div>
    </div>
  ` : ''}
  ${this.state_.stage === 'needs_words' ? html`
    <div class="step" id="needsWords">
      <h3>Type your 12 words</h3>
      <p>They're on your other device: Settings, Sync &amp; devices, Add a
        device.</p>
      <cr-textarea id="words" label="12 words, with spaces between them" rows="2"
          autofocus .value="${this.typedWords_}"
          ?invalid="${this.wordsAreWrong_}"
          @value-changed="${this.onTypedWordsValueChanged_}">
      </cr-textarea>
      <div class="problem" role="alert" ?hidden="${!this.wordsAreWrong_}">
        These aren't the words of your other device. Check the spelling.
      </div>
      <div class="buttons">
        <cr-button id="useWords" class="action-button"
            ?disabled="${!this.typedWords_.trim()}"
            @click="${this.onUseWordsClick_}">Continue</cr-button>
        <cr-button @click="${this.onCancelClick_}">Cancel</cr-button>
      </div>
    </div>
  ` : ''}
  ${this.state_.stage === 'signed_out' ? html`
    <div class="step" id="signedOut">
      <h3>Dropbox needs you to sign in again</h3>
      <p>Syncing is paused. Nothing is lost.</p>
      <div class="buttons">
        <cr-button class="action-button" id="reconnect"
            @click="${this.onConnectClick_}">Connect Dropbox</cr-button>
        <cr-button @click="${this.onDisconnectClick_}">
          ${this.stopping_ ? 'Really stop?' : 'Stop syncing'}
        </cr-button>
      </div>
    </div>
  ` : ''}
  ${this.state_.stage === 'on' ? html`
    <div class="cr-row first" id="status">
      <div class="flex cr-padded-text">
        <div role="status">${this.getStatus_()}</div>
      </div>
      <cr-button id="syncNow" ?disabled="${this.state_.busy}"
          @click="${this.onSyncNowClick_}">Sync now</cr-button>
    </div>
    ${this.state_.devices.map(device => html`
      <div class="hr">
        <div class="device" data-id="${device.id}">
          <div class="device-icon">
            <cr-icon icon="${this.getIcon_(device)}"></cr-icon>
          </div>
          ${this.renaming_ === device.id ? html`
            <cr-input class="name-field" maxlength="60" aria-label="Name"
                .value="${this.newName_}"
                @value-changed="${this.onNewNameValueChanged_}"
                @keydown="${this.onNameKeydown_}">
            </cr-input>
            <cr-button class="action-button" ?disabled="${!this.newName_.trim()}"
                @click="${this.onSaveNameClick_}">Save</cr-button>
          ` : html`
            <div class="device-text">
              <div class="device-name">${device.name}
                ${device.isThis ? html`
                  <span class="this-device">This device</span>` : ''}
              </div>
              <div class="secondary">${this.getDetail_(device)}</div>
            </div>
            ${this.countTabs_(device) && !device.isThis ? html`
              <cr-button data-id="${device.id}" @click="${this.onShowTabsClick_}"
                  aria-expanded="${this.open_ === device.id}">
                ${this.open_ === device.id ? 'Hide tabs' : 'Show tabs'}
              </cr-button>` : ''}
            <cr-button data-id="${device.id}" class="rename"
                @click="${this.onRenameClick_}">Rename</cr-button>
            ${!device.isThis ? html`
              <cr-button data-id="${device.id}" class="remove"
                  @click="${this.onRemoveClick_}">
                ${this.removing_ === device.id ? 'Really remove?' : 'Remove'}
              </cr-button>` : ''}
          `}
        </div>
        ${this.open_ === device.id ? html`
          <div class="tabs">
            ${device.windows.map((window, index) => html`
              <div class="space">
                <div class="space-name">${window.space || 'Open tabs'}</div>
                <cr-button data-id="${device.id}" data-window="${index}"
                    @click="${this.onOpenAllClick_}">Open all here</cr-button>
              </div>
              ${window.tabs.map(tab => html`
                <button class="tab" title="${tab.u}" data-address="${tab.u}"
                    @click="${this.onTabClick_}">${tab.t || tab.u}</button>`)}
            `)}
          </div>` : ''}
      </div>`)}
  ` : ''}
  ${this.getProblem_() ? html`
    <div class="cr-row">
      <div class="problem" role="alert" id="problem">${this.getProblem_()}</div>
    </div>
  ` : ''}
</settings-section>
${this.state_.stage === 'on' ? html`
  <settings-section page-title="Add or stop" id="manage">
    <div class="cr-row first">
      <div class="flex cr-padded-text">
        <div>Add a device</div>
        <div class="secondary">
          Open Settings, Sync &amp; devices on it and connect the same Dropbox.
          Then type these words, or scan the code with a phone.
        </div>
      </div>
      <cr-button id="showWords" @click="${this.onShowWordsClick_}">
        ${this.words_.length ? 'Hide' : 'Show my words'}
      </cr-button>
    </div>
    ${this.words_.length ? html`
      <div class="step">
        <div class="add-device">
          <canvas id="code" role="img" aria-label="Code for a phone's camera">
          </canvas>
          <ol class="words">
            ${this.words_.map((word, index) => html`
              <li><span class="number">${index + 1}</span>${word}</li>
            `)}
          </ol>
        </div>
        <p>Show these to nobody else. They open everything that is synced.</p>
      </div>` : ''}
    <div class="cr-row">
      <div class="flex cr-padded-text">
        <div>Stop syncing on this device</div>
        <div class="secondary">Everything stays here and on your other devices.
        </div>
      </div>
      <cr-button id="disconnect" @click="${this.onDisconnectClick_}">
        ${this.stopping_ ? 'Really stop?' : 'Stop'}
      </cr-button>
    </div>
  </settings-section>
` : ''}
<!--_html_template_end_-->`;
  // clang-format on
}
