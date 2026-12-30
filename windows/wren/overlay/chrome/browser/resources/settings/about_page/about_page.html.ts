// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

import {html} from '//resources/lit/v3_0/lit.rollup.js';

import {RestartType} from '../relaunch_mixin_lit.js';

import type {SettingsAboutPageElement} from './about_page.js';

export function getHtml(this: SettingsAboutPageElement) {
  // clang-format off
  return html`<!--_html_template_start_-->
<settings-section page-title="$i18n{aboutPageTitle}">
  <div class="cr-row two-line first">
    <img id="productLogo"
        srcset="chrome://theme/current-channel-logo@1x 1x,
                chrome://theme/current-channel-logo@2x 2x"
        alt="$i18n{aboutProductLogoAlt}"
        role="presentation">
    <div class="product-title">$i18n{aboutProductTitle}</div>
  </div>
  <div class="cr-row two-line">
    <!-- Set the icon from the iconset (when it's obsolete/EOL and
      when update is done) or set the src (when it's updating). -->
<if expr="not is_chromeos">
    <div class="icon-container"
        ?hidden="${!this.shouldShowIcons_()}">
      <cr-icon
          ?hidden="${this.shouldShowThrobber_()}"
          icon="${this.getUpdateStatusIcon_()}">
      </cr-icon>
      <img id="throbber" src="chrome://resources/images/throbber_small.svg"
          ?hidden="${!this.shouldShowThrobber_()}">
    </div>
</if>
    <div class="flex cr-padded-text">
<if expr="not is_chromeos">
      <div id="updateStatusMessage" ?hidden="${!this.showUpdateStatus_}">
        <div role="alert" aria-live="polite"
            .innerHTML="${this.getUpdateStatusMessage_()}">
        </div>
      </div>
      <span id="deprecationWarning"
          ?hidden="${!this.obsoleteSystemInfo_.obsolete}">
        $i18n{aboutObsoleteSystem}
        <a href="$i18n{aboutObsoleteSystemURL}" target="_blank"
            aria-label="$i18nPolymer{aboutLearnMoreSystemRequirements}">
          $i18n{learnMore}
        </a>
      </span>
</if>
      <div class="secondary">$i18n{aboutBrowserVersion}</div>
    </div>
<if expr="not is_chromeos">
    <div class="separator" ?hidden="${!this.showButtonContainer_}"></div>
    <span id="buttonContainer" ?hidden="${!this.showButtonContainer_}">
      <cr-button id="relaunch" ?hidden="${!this.showRelaunch_}"
          @click="${this.onRelaunchClick_}">
        $i18n{aboutRelaunch}
      </cr-button>
    </span>
</if>
  </div>
<if expr="_google_chrome and is_macosx">
  ${!this.promoteUpdaterStatus_.hidden ? html`
    <div id="promoteUpdater"
        class="cr-row ${this.getPromoteUpdaterClass_()}"
        ?actionable="${this.promoteUpdaterStatus_.actionable}"
        @click="${this.onPromoteUpdaterClick_}">
      <div class="flex">
        ${this.promoteUpdaterStatus_.text}
      </div>
      <cr-icon-button class="subpage-arrow"
          ?hidden="${!this.promoteUpdaterStatus_.actionable}"
          ?disabled="${this.promoteUpdaterStatus_.disabled}"
          aria-label="${this.promoteUpdaterStatus_.text}"></cr-icon-button>
    </div>
  ` : ''}
</if>
<if expr="_google_chrome">
  <cr-link-row class="hr" id="reportIssue" @click="${this.onReportIssueClick_}"
      ?hidden="${!this.feedbackAllowedPref_?.value}"
      label="$i18n{aboutReportAnIssue}" external></cr-link-row>
  <cr-link-row class="hr" id="privacyPolicy"
      @click="${this.onPrivacyPolicyClick_}" label="$i18n{aboutPrivacyPolicy}"
      external></cr-link-row>
</if>
  <cr-link-row class="hr" @click="${this.onManagementPageClick_}"
      start-icon="${this.managedByIcon_}" label="$i18n{managementPage}"
      role-description="$i18n{subpageArrowRoleDescription}"
      ?hidden="${!this.isManaged_}"></cr-link-row>
</settings-section>

${this.reportsAvailable_ ? html`
<settings-section id="feedback" page-title="Send feedback">
  ${this.feedbackSent_ ? html`
    <div class="cr-row first feedback-done" role="status">
      <cr-icon icon="cr:check-circle"></cr-icon>
      <div class="flex cr-padded-text">Thank you. Your feedback was sent.</div>
      <cr-button id="feedbackAgain" @click="${this.onFeedbackAgainClick_}">
        Send more
      </cr-button>
    </div>
  ` : html`
    <div class="feedback-form">
      <cr-textarea id="feedbackMessage" label="What went wrong, or what would you like?"
          rows="4" maxlength="4000" .value="${this.feedbackMessage_}"
          ?disabled="${this.feedbackSending_}"
          @value-changed="${this.onFeedbackMessageValueChanged_}">
      </cr-textarea>
      <cr-input id="feedbackEmail" type="email" maxlength="200"
          label="Your email, if you'd like a reply (optional)"
          .value="${this.feedbackEmail_}" ?disabled="${this.feedbackSending_}"
          @value-changed="${this.onFeedbackEmailValueChanged_}">
      </cr-input>
      <div class="feedback-buttons">
        <input id="feedbackFile" type="file" hidden
            accept="image/png,image/jpeg,image/webp"
            @change="${this.onFeedbackFileChange_}">
        <cr-button id="feedbackPicture" ?disabled="${this.feedbackSending_}"
            @click="${this.onFeedbackPictureClick_}">
          ${this.feedbackPictureName_ ? 'Remove picture' : 'Add a picture'}
        </cr-button>
        <div class="flex secondary feedback-picture-name">
          ${this.feedbackPictureName_}
        </div>
        <cr-button id="feedbackSend" class="action-button"
            ?disabled="${this.feedbackSending_ || !this.feedbackMessage_.trim()}"
            @click="${this.onFeedbackSendClick_}">
          ${this.feedbackSending_ ? 'Sending…' : 'Send'}
        </cr-button>
      </div>
      <div class="feedback-problem" role="alert"
          ?hidden="${!this.feedbackProblem_}">${this.feedbackProblem_}</div>
      <div class="secondary">
        Wren sends what you write here, its own version and your system's
        version. Nothing about the pages you visit.
      </div>
    </div>
  `}
</settings-section>
` : ''}

<settings-section>
  <div class="info-sections">
    <div class="info-section">
      <div class="secondary">$i18n{aboutProductCopyright}</div>
    </div>

    <div class="info-section">
      <div class="secondary">$i18nRaw{aboutProductLicense}</div>
    </div>
<if expr="_google_chrome or _is_chrome_for_testing_branded">
    <div class="secondary">
      <a id="tos" href="$i18n{aboutTermsURL}">$i18n{aboutProductTos}</a>
    </div>
</if>
<if expr="not is_chromeos">
    ${this.shouldShowRelaunchDialog ? html`
      <relaunch-confirmation-dialog .restartType="${RestartType.RELAUNCH}"
          @close="${this.onRelaunchDialogClose}"></relaunch-confirmation-dialog>
    ` : ''}
</if>
  </div>
</settings-section>
<!--_html_template_end_-->`;
  // clang-format on
}
