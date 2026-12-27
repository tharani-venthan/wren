// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: the New Tab page's bookmark sections. Each section is a bookmark
// folder, shown as a row of tabs with the folder's sites as tiles under them.
// "All" shows every section at once.

import {CrLitElement} from 'chrome://resources/lit/v3_0/lit.rollup.js';

import {getCss} from './wren_sections.css.js';
import {getHtml} from './wren_sections.html.js';
import {getProxy} from './wren_sections_proxy.js';
import type {Section, Site, WrenSectionsProxy} from './wren_sections_proxy.js';

// The tab that shows every section.
export const ALL = 'all';
const STORE_KEY = 'wren.ntp.section';
// How long "Undo" stays after a site is removed.
const UNDO_MS = 7000;

export interface Removed {
  sectionId: string;
  site: Site;
}

// One block under the tabs: a section's tiles, with its name above them in
// All, and with the "Add a site" tile when the section is shown on its own.
export interface Group {
  section: Section;
  heading: boolean;
  add: boolean;
}

export class WrenSectionsElement extends CrLitElement {
  static get is() {
    return 'wren-sections';
  }

  static override get styles() {
    return getCss();
  }

  override render() {
    return getHtml.bind(this)();
  }

  static override get properties() {
    return {
      sections_: {type: Array},
      loaded_: {type: Boolean},
      selected_: {type: String},
      trail_: {type: Array},
      naming_: {type: Boolean},
      renaming_: {type: String},
      menuFor_: {type: String},
      confirming_: {type: Boolean},
      addingTo_: {type: String},
      addError_: {type: Boolean},
      removed_: {type: Object},
    };
  }

  protected accessor sections_: Section[] = [];
  protected accessor loaded_: boolean = false;
  // The chosen tab: a section's id, or ALL.
  protected accessor selected_: string = ALL;
  // The folders opened inside the chosen section, outermost first.
  protected accessor trail_: Section[] = [];
  // Typing the name of a new section.
  protected accessor naming_: boolean = false;
  // The id of the section being renamed.
  protected accessor renaming_: string = '';
  // The id of the section whose menu is open.
  protected accessor menuFor_: string = '';
  // The open menu is asking before it deletes.
  protected accessor confirming_: boolean = false;
  // The id of the section a site is being added to.
  protected accessor addingTo_: string = '';
  protected accessor addError_: boolean = false;
  // The site just removed, while it can still be put back.
  protected accessor removed_: Removed|null = null;

  private proxy_: WrenSectionsProxy = getProxy();
  private undoTimer_: number = 0;
  private retries_: number = 0;
  private onVisible_ = () => {
    if (document.visibilityState === 'visible') {
      this.load_();
    }
  };
  private onDocumentClick_ = () => this.closeMenu_();

  override connectedCallback() {
    super.connectedCallback();
    this.selected_ = window.localStorage.getItem(STORE_KEY) || ALL;
    this.load_();
    // Bookmarks change in other tabs and windows; catch up when looked at.
    document.addEventListener('visibilitychange', this.onVisible_);
    document.addEventListener('click', this.onDocumentClick_);
  }

  override disconnectedCallback() {
    super.disconnectedCallback();
    document.removeEventListener('visibilitychange', this.onVisible_);
    document.removeEventListener('click', this.onDocumentClick_);
    window.clearTimeout(this.undoTimer_);
  }

  private async load_() {
    const sections = await this.proxy_.getSections();
    // Bookmarks may still be loading right after Wren starts.
    if (sections.length === 0 && !this.loaded_ && this.retries_ < 3) {
      this.retries_++;
      window.setTimeout(() => this.load_(), 400);
      return;
    }
    this.sections_ = sections;
    this.loaded_ = true;
    if (this.selected_ !== ALL &&
        !sections.some(section => section.id === this.selected_)) {
      this.select_(ALL);
    }
    // Refresh the folder that is open, if it is still there.
    if (this.trail_.length > 0) {
      const open = this.trail_[this.trail_.length - 1]!;
      const fresh = await this.proxy_.getFolder(open.id);
      this.trail_ = fresh ? [...this.trail_.slice(0, -1), fresh] : [];
    }
  }

  private select_(id: string) {
    this.selected_ = id;
    this.trail_ = [];
    window.localStorage.setItem(STORE_KEY, id);
  }

  // The section whose tab is chosen, if it isn't All.
  protected current_(): Section|null {
    return this.sections_.find(section => section.id === this.selected_) ||
        null;
  }

  // What the tiles show: the open folder, or the chosen section.
  protected shown_(): Section|null {
    return this.trail_.length > 0 ? this.trail_[this.trail_.length - 1]! :
                                    this.current_();
  }

  protected isEmpty_(): boolean {
    return this.loaded_ && this.sections_.length === 0;
  }

  // What shows under the tabs. All shows every section that has something in
  // it, without "Add a site": one after every section would be noise.
  protected groups_(): Group[] {
    if (this.isEmpty_()) {
      return [];
    }
    if (this.selected_ === ALL) {
      return this.sections_.filter(section => section.sites.length > 0)
          .map(section => ({section: section, heading: true, add: false}));
    }
    const shown = this.shown_();
    return shown ? [{section: shown, heading: false, add: true}] : [];
  }

  protected titleOf_(section: Section): string {
    return section.isRoot ? 'Favourites' : section.title;
  }

  protected isSelected_(id: string): boolean {
    return this.selected_ === id;
  }

  // The chosen section's own small menu button. Favourites has none: it
  // can't be renamed or removed.
  protected showsMore_(section: Section): boolean {
    return this.selected_ === section.id && !section.isRoot;
  }

  protected deleteQuestion_(section: Section): string {
    const count = section.sites.length;
    return `Delete “${section.title}” and its ${count} ${
        count === 1 ? 'site' : 'sites'}?`;
  }

  // Inside a folder of the chosen section, the way back shows.
  protected inFolder_(): boolean {
    return this.trail_.length > 0 && this.current_() !== null;
  }

  protected currentTitle_(): string {
    const current = this.current_();
    return current ? this.titleOf_(current) : '';
  }

  protected removedLabel_(): string {
    return this.removed_ ? `Removed “${this.labelFor_(this.removed_.site)}”` :
                           '';
  }

  protected faviconFor_(url: string): string {
    const favicon = new URL('chrome://favicon2/');
    favicon.searchParams.set('size', '32');
    favicon.searchParams.set('scaleFactor', '2x');
    favicon.searchParams.set('showFallbackMonogram', '');
    favicon.searchParams.set('pageUrl', url);
    return favicon.href;
  }

  protected labelFor_(site: Site): string {
    if (site.title) {
      return site.title;
    }
    try {
      return new URL(site.url).hostname.replace(/^www\./, '');
    } catch {
      return site.url;
    }
  }

  protected onTabClick_(e: Event) {
    const id = (e.currentTarget as HTMLElement).dataset['id']!;
    this.closeMenu_();
    this.select_(id);
  }

  // Right-click, or the small button on the chosen tab, opens its menu.
  protected onTabContextmenu_(e: Event) {
    this.toggleMenu_(e);
  }

  protected onMoreClick_(e: Event) {
    this.toggleMenu_(e);
  }

  private toggleMenu_(e: Event) {
    e.preventDefault();
    e.stopPropagation();
    const id = (e.currentTarget as HTMLElement).dataset['id']!;
    const section = this.sections_.find(s => s.id === id);
    if (!section || section.isRoot) {
      return;
    }
    this.confirming_ = false;
    this.menuFor_ = this.menuFor_ === id ? '' : id;
  }

  protected onMenuClick_(e: Event) {
    // Clicks in the menu don't count as clicks outside it.
    e.stopPropagation();
  }

  private closeMenu_() {
    this.menuFor_ = '';
    this.confirming_ = false;
  }

  protected onRenameClick_() {
    this.renaming_ = this.menuFor_;
    this.closeMenu_();
    this.focusSoon_('#renameInput');
  }

  protected onRenameKeydown_(e: KeyboardEvent) {
    if (e.key === 'Enter') {
      this.finishRename_(e.currentTarget as HTMLInputElement);
    } else if (e.key === 'Escape') {
      this.renaming_ = '';
    }
  }

  protected onRenameBlur_(e: Event) {
    this.finishRename_(e.currentTarget as HTMLInputElement);
  }

  private finishRename_(input: HTMLInputElement) {
    const id = this.renaming_;
    const title = input.value.trim();
    if (!id) {
      return;
    }
    this.renaming_ = '';
    const section = this.sections_.find(s => s.id === id);
    if (!section || !title || title === section.title) {
      return;
    }
    this.proxy_.renameNode(id, title);
    this.sections_ = this.sections_.map(
        s => s.id === id ? {...s, title: title} : s);
  }

  protected onDeleteClick_() {
    const section = this.sections_.find(s => s.id === this.menuFor_);
    if (!section) {
      return;
    }
    // An empty section goes at once; one with sites asks first.
    if (section.sites.length > 0 && !this.confirming_) {
      this.confirming_ = true;
      return;
    }
    this.proxy_.removeNode(section.id);
    this.sections_ = this.sections_.filter(s => s.id !== section.id);
    this.closeMenu_();
    if (this.selected_ === section.id) {
      this.select_(ALL);
    }
  }

  protected onNewSectionClick_() {
    this.closeMenu_();
    this.naming_ = true;
    this.focusSoon_('#newSectionInput');
  }

  protected onNewSectionKeydown_(e: KeyboardEvent) {
    if (e.key === 'Enter') {
      this.finishNewSection_(e.currentTarget as HTMLInputElement);
    } else if (e.key === 'Escape') {
      this.naming_ = false;
    }
  }

  protected onNewSectionBlur_(e: Event) {
    this.finishNewSection_(e.currentTarget as HTMLInputElement);
  }

  private async finishNewSection_(input: HTMLInputElement) {
    if (!this.naming_) {
      return;
    }
    const title = input.value.trim();
    this.naming_ = false;
    if (!title) {
      return;
    }
    const id = await this.proxy_.addSection(title);
    if (!id) {
      return;
    }
    await this.load_();
    this.select_(id);
  }

  protected onFolderClick_(e: Event) {
    const id = (e.currentTarget as HTMLElement).dataset['id']!;
    this.openFolder_(id);
  }

  private async openFolder_(id: string) {
    const folder = await this.proxy_.getFolder(id);
    if (!folder) {
      return;
    }
    // From All, a folder opens inside the section it belongs to.
    if (this.selected_ === ALL) {
      const home = this.sections_.find(
          section => section.sites.some(site => site.id === id));
      if (home) {
        this.selected_ = home.id;
        window.localStorage.setItem(STORE_KEY, home.id);
      }
    }
    this.trail_ = [...this.trail_, folder];
  }

  protected onBackClick_() {
    this.trail_ = this.trail_.slice(0, -1);
  }

  protected onAddSiteClick_(e: Event) {
    const id = (e.currentTarget as HTMLElement).dataset['id']!;
    this.addingTo_ = id;
    this.addError_ = false;
    this.updateComplete.then(() => {
      const dialog = this.shadowRoot.querySelector<HTMLDialogElement>('#add');
      if (dialog && !dialog.open) {
        dialog.showModal();
      }
    });
  }

  protected onAddCancelClick_() {
    this.closeAdd_();
  }

  protected onAddClose_() {
    this.addingTo_ = '';
  }

  private closeAdd_() {
    const dialog = this.shadowRoot.querySelector<HTMLDialogElement>('#add');
    if (dialog && dialog.open) {
      dialog.close();
    }
    this.addingTo_ = '';
  }

  protected async onAddSubmit_(e: Event) {
    e.preventDefault();
    const url =
        this.shadowRoot.querySelector<HTMLInputElement>('#addUrl')!.value
            .trim();
    const title =
        this.shadowRoot.querySelector<HTMLInputElement>('#addTitle')!.value
            .trim();
    if (!url) {
      this.addError_ = true;
      return;
    }
    const added = await this.proxy_.addSite(this.addingTo_, title, url);
    if (!added) {
      this.addError_ = true;
      return;
    }
    this.closeAdd_();
    this.load_();
  }

  protected onRemoveSiteClick_(e: Event) {
    // The button sits on the tile's link; don't follow it.
    e.preventDefault();
    e.stopPropagation();
    const target = e.currentTarget as HTMLElement;
    const id = target.dataset['id']!;
    const sectionId = target.dataset['section']!;
    const holder = this.trail_.find(folder => folder.id === sectionId) ||
        this.sections_.find(section => section.id === sectionId);
    const site = holder ? holder.sites.find(s => s.id === id) : undefined;
    if (!site) {
      return;
    }
    this.proxy_.removeNode(id);
    const without = (section: Section) => section.id === sectionId ?
        {...section, sites: section.sites.filter(s => s.id !== id)} :
        section;
    this.sections_ = this.sections_.map(without);
    this.trail_ = this.trail_.map(without);
    this.removed_ = {sectionId: sectionId, site: site};
    window.clearTimeout(this.undoTimer_);
    this.undoTimer_ = window.setTimeout(() => this.removed_ = null, UNDO_MS);
  }

  protected async onUndoClick_() {
    const removed = this.removed_;
    if (!removed) {
      return;
    }
    this.removed_ = null;
    window.clearTimeout(this.undoTimer_);
    await this.proxy_.addSite(
        removed.sectionId, removed.site.title, removed.site.url);
    this.load_();
  }

  private focusSoon_(selector: string) {
    this.updateComplete.then(() => {
      const input = this.shadowRoot.querySelector<HTMLInputElement>(selector);
      if (input) {
        input.focus();
        input.select();
      }
    });
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'wren-sections': WrenSectionsElement;
  }
}

customElements.define(WrenSectionsElement.is, WrenSectionsElement);
