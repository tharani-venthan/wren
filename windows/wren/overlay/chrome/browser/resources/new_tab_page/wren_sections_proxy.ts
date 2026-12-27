// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: where the New Tab page's bookmark sections get their sites from. The
// browser keeps them as ordinary bookmark folders.

import {browserProxyFactory} from './new_tab_page.mojom-webui.js';

export interface Site {
  id: string;
  title: string;
  // Empty for a folder.
  url: string;
  isFolder: boolean;
  // How many things a folder holds.
  count: number;
}

export interface Section {
  id: string;
  title: string;
  // The sites that are in no folder. Can't be renamed or removed.
  isRoot: boolean;
  sites: Site[];
}

export interface WrenSectionsProxy {
  getSections(): Promise<Section[]>;
  getFolder(id: string): Promise<Section|null>;
  // Returns the new section's id, or an empty string.
  addSection(title: string): Promise<string>;
  renameNode(id: string, title: string): void;
  removeNode(id: string): void;
  addSite(sectionId: string, title: string, url: string): Promise<boolean>;
}

class WrenSectionsProxyImpl implements WrenSectionsProxy {
  private handler_ = browserProxyFactory.getInstance().handler;

  async getSections(): Promise<Section[]> {
    const {sections} = await this.handler_.getWrenSections();
    return sections;
  }

  async getFolder(id: string): Promise<Section|null> {
    const {folder} = await this.handler_.getWrenFolder(id);
    return folder;
  }

  async addSection(title: string): Promise<string> {
    const {id} = await this.handler_.addWrenSection(title);
    return id;
  }

  renameNode(id: string, title: string) {
    this.handler_.renameWrenNode(id, title);
  }

  removeNode(id: string) {
    this.handler_.removeWrenNode(id);
  }

  async addSite(sectionId: string, title: string, url: string):
      Promise<boolean> {
    const {added} = await this.handler_.addWrenSite(sectionId, title, url);
    return added;
  }
}

let instance: WrenSectionsProxy|null = null;

export function getProxy(): WrenSectionsProxy {
  return instance || (instance = new WrenSectionsProxyImpl());
}

export function setProxyForTesting(proxy: WrenSectionsProxy) {
  instance = proxy;
}
