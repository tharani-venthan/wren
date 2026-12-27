// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

import {html} from '//resources/lit/v3_0/lit.rollup.js';

import type {WrenSectionsElement} from './wren_sections.js';
import {ALL} from './wren_sections.js';

export function getHtml(this: WrenSectionsElement) {
  // clang-format off
  return html`<!--_html_template_start_-->
  <div id="bar">
    <div id="tabs" role="tablist" aria-label="Sections">
      <button class="tab" role="tab" data-id="${ALL}"
          aria-selected="${this.isSelected_(ALL)}"
          @click="${this.onTabClick_}">All</button>
      ${this.sections_.map(section => html`${
          this.renaming_ === section.id ? html`
        <input id="renameInput" class="name-input" .value="${section.title}"
            maxlength="60" aria-label="Section name"
            @keydown="${this.onRenameKeydown_}" @blur="${this.onRenameBlur_}">
      ` : html`
        <span class="tab-wrap">
          <button class="tab" role="tab" data-id="${section.id}"
              aria-selected="${this.isSelected_(section.id)}"
              @click="${this.onTabClick_}"
              @contextmenu="${this.onTabContextmenu_}">
            ${this.titleOf_(section)}
          </button>
          ${this.showsMore_(section) ? html`
            <button class="more" data-id="${section.id}"
                title="Rename or delete"
                aria-label="Rename or delete ${section.title}"
                aria-expanded="${this.menuFor_ === section.id}"
                @click="${this.onMoreClick_}">
              <svg viewBox="0 0 16 16" aria-hidden="true">
                <circle cx="3.5" cy="8" r="1.2"/>
                <circle cx="8" cy="8" r="1.2"/>
                <circle cx="12.5" cy="8" r="1.2"/>
              </svg>
            </button>` : ''}
          ${this.menuFor_ === section.id ? html`
            <div class="menu" role="menu" @click="${this.onMenuClick_}">
              ${this.confirming_ ? html`
                <p>${this.deleteQuestion_(section)}</p>
              ` : html`
                <button role="menuitem" @click="${this.onRenameClick_}">
                  Rename
                </button>`}
              <button class="danger" role="menuitem"
                  @click="${this.onDeleteClick_}">Delete</button>
            </div>` : ''}
        </span>`}`)}
      ${this.naming_ ? html`
        <input id="newSectionInput" class="name-input"
            placeholder="Section name" maxlength="60"
            aria-label="New section name"
            @keydown="${this.onNewSectionKeydown_}"
            @blur="${this.onNewSectionBlur_}">
      ` : html`
        <button id="newSection" class="tab plus" title="New section"
            aria-label="New section" @click="${this.onNewSectionClick_}">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M8 3.5v9M3.5 8h9"/>
          </svg>
        </button>`}
    </div>
    <div id="links">
      <a class="link" href="chrome://bookmarks/" title="All bookmarks">
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4.5 2.5h7v11L8 11l-3.5 2.5z"/>
        </svg>
        <span>Bookmarks</span>
      </a>
      <a class="link" href="chrome://history/" title="History">
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <circle cx="8" cy="8" r="5.5"/><path d="M8 5v3.2l2 1.3"/>
        </svg>
        <span>History</span>
      </a>
    </div>
  </div>

  <div id="body">
    ${this.isEmpty_() ? html`
      <div id="empty">
        <h2>Your saved sites live here</h2>
        <p>Make a section for anything: work, reading, travel. Each one is
          a bookmark folder, so it shows wherever your bookmarks do.</p>
        <div class="actions">
          <button class="primary" @click="${this.onNewSectionClick_}">
            New section
          </button>
          <a class="quiet" href="chrome://settings/importData">
            Bring bookmarks from another browser
          </a>
        </div>
      </div>` : ''}

    ${this.inFolder_() ? html`
      <div id="trail">
        <button class="back" @click="${this.onBackClick_}" aria-label="Back">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M9.5 3.5L5 8l4.5 4.5"/>
          </svg>
        </button>
        <span>${this.currentTitle_()}</span>
        ${this.trail_.map(folder => html`
          <span class="sep">/</span><span>${folder.title}</span>`)}
      </div>` : ''}

    ${this.groups_().map(group => html`
      <section>
        ${group.heading ? html`
          <h3>
            <button class="heading" data-id="${group.section.id}"
                @click="${this.onTabClick_}">
              ${this.titleOf_(group.section)}
            </button>
          </h3>` : ''}
        <div class="grid">
          ${group.section.sites.map(site => html`${site.isFolder ? html`
            <button class="tile folder" data-id="${site.id}"
                title="${site.title}" @click="${this.onFolderClick_}">
              <span class="icon">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 6.5A1.5 1.5 0 0 1 5.5 5h4.1l2 2h6.9A1.5 1.5 0 0
                      1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4
                      17.5z"/>
                </svg>
              </span>
              <span class="name">${site.title}</span>
              <span class="count">${site.count}</span>
            </button>
          ` : html`
            <a class="tile" href="${site.url}" title="${this.labelFor_(site)}">
              <span class="icon">
                <img src="${this.faviconFor_(site.url)}" alt=""
                    draggable="false">
              </span>
              <span class="name">${this.labelFor_(site)}</span>
              <button class="remove" data-id="${site.id}"
                  data-section="${group.section.id}" title="Remove"
                  aria-label="Remove ${this.labelFor_(site)}"
                  @click="${this.onRemoveSiteClick_}">
                <svg viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M4.5 4.5l7 7m0-7l-7 7"/>
                </svg>
              </button>
            </a>`}`)}
          ${group.add ? html`
            <button class="tile add" data-id="${group.section.id}"
                title="Add a site to ${this.titleOf_(group.section)}"
                @click="${this.onAddSiteClick_}">
              <span class="icon">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 6v12M6 12h12"/>
                </svg>
              </span>
              <span class="name">Add a site</span>
            </button>` : ''}
        </div>
      </section>`)}
  </div>

  ${this.removed_ ? html`
    <div id="toast" role="status">
      <span>${this.removedLabel_()}</span>
      <button @click="${this.onUndoClick_}">Undo</button>
    </div>` : ''}

  ${this.addingTo_ ? html`
    <dialog id="add" @close="${this.onAddClose_}">
      <form @submit="${this.onAddSubmit_}">
        <h2>Add a site</h2>
        <label>
          <span>Web address</span>
          <input id="addUrl" type="text" inputmode="url" autofocus
              placeholder="example.com" autocomplete="off" spellcheck="false">
        </label>
        <label>
          <span>Name <i>(optional)</i></span>
          <input id="addTitle" type="text" maxlength="80" autocomplete="off">
        </label>
        ${this.addError_ ? html`
          <p class="error" role="alert">
            That doesn't look like a web address. Try something like
            example.com.
          </p>` : ''}
        <div class="actions">
          <button type="button" class="quiet"
              @click="${this.onAddCancelClick_}">
            Cancel
          </button>
          <button type="submit" class="primary">Add</button>
        </div>
      </form>
    </dialog>` : ''}
  <!--_html_template_end_-->`;
  // clang-format on
}
