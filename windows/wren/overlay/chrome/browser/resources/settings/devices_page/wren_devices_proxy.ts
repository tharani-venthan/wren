// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: what the "Sync & devices" page asks the browser for.

import {sendWithPromise} from 'chrome://resources/js/cr.js';

export type Stage =
    'off'|'connecting'|'needs_words'|'new_words'|'on'|'signed_out';

export interface OpenTab {
  t: string;
  u: string;
}

export interface OpenWindow {
  // The name of the space, or empty.
  space: string;
  tabs: OpenTab[];
}

export interface Device {
  id: string;
  name: string;
  type: string;
  isThis: boolean;
  // Milliseconds since 1970.
  lastSync?: number;
  windows: OpenWindow[];
}

export interface SyncState {
  available: boolean;
  stage: Stage;
  problem: string;
  busy: boolean;
  lastSync?: number;
  words?: string[];
  devices: Device[];
}

export interface Words {
  words: string[];
  // A QR code: a line of 0s and 1s per row.
  code: string[];
}

export interface WrenDevicesProxy {
  getState(): Promise<SyncState>;
  connect(): void;
  cancel(): void;
  useWords(words: string): Promise<boolean>;
  wordsKept(): void;
  getWords(): Promise<Words>;
  syncNow(): void;
  rename(id: string, name: string): void;
  remove(id: string): void;
  disconnect(): void;
  openTabs(addresses: string[]): void;
}

export class WrenDevicesProxyImpl implements WrenDevicesProxy {
  getState(): Promise<SyncState> {
    return sendWithPromise('wrenSyncGetState');
  }

  connect() {
    chrome.send('wrenSyncConnect');
  }

  cancel() {
    chrome.send('wrenSyncCancel');
  }

  useWords(words: string): Promise<boolean> {
    return sendWithPromise('wrenSyncUseWords', words);
  }

  wordsKept() {
    chrome.send('wrenSyncWordsKept');
  }

  getWords(): Promise<Words> {
    return sendWithPromise('wrenSyncGetWords');
  }

  syncNow() {
    chrome.send('wrenSyncNow');
  }

  rename(id: string, name: string) {
    chrome.send('wrenSyncRename', [id, name]);
  }

  remove(id: string) {
    chrome.send('wrenSyncRemove', [id]);
  }

  disconnect() {
    chrome.send('wrenSyncDisconnect');
  }

  openTabs(addresses: string[]) {
    chrome.send('wrenSyncOpenTabs', [addresses]);
  }

  static getInstance(): WrenDevicesProxy {
    return instance || (instance = new WrenDevicesProxyImpl());
  }

  static setInstance(proxy: WrenDevicesProxy) {
    instance = proxy;
  }
}

let instance: WrenDevicesProxy|null = null;
