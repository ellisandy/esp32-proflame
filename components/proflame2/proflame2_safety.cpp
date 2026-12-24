// esp32-proflame additions to ProFlame2Component: runtime limit, boot OFF,
// settings kept in flash, extend and emergency-off buttons.
// Behaviour is specified in docs/design.md sections 7 and 9.

#include "proflame2_cc1101.h"
#include "proflame2_entities.h"
#include "esphome/core/log.h"
#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include <cmath>

namespace esphome {
namespace proflame2 {

static const char *const TAG = "proflame2.safety";

static constexpr uint32_t kWarnBeforeLimitMs = 15UL * 60UL * 1000UL;
static constexpr uint32_t kExtraOffGapMs = 300;
static constexpr uint32_t kRemainingPublishMs = 30UL * 1000UL;
static constexpr uint32_t kSaveCheckMs = 1000;

void ProFlame2Component::safety_setup_() {
  this->pref_settings_ = global_preferences->make_preference<PersistedSettings>(
      fnv1_hash("proflame2_settings_v2"));

  PersistedSettings stored{};
  const bool have = this->pref_settings_.load(&stored) &&
                    stored.version == kSettingsVersion;
  if (have) {
    // Restore only what the user can change; a feature without an entity is
    // not fitted and keeps its configured value.
    if (this->flame_number_ != nullptr && stored.flame <= 6)
      this->current_state_.flame_level = stored.flame;
    if (this->fan_number_ != nullptr && stored.fan <= 6)
      this->current_state_.fan_level = stored.fan;
    if (this->light_state_ != nullptr && stored.light <= 6)
      this->remembered_light_level_ = stored.light;
    if (this->secondary_flame_switch_ != nullptr) {
      this->current_state_.secondary_flame = stored.secondary != 0;
      this->remembered_secondary_flame_ = stored.secondary != 0;
    }
    if (this->aux_switch_ != nullptr)
      this->current_state_.aux_power = stored.aux != 0;
    if (this->pilot_switch_ != nullptr)
      this->current_state_.pilot_cpi = stored.pilot_cpi != 0;
    // The user's runtime limit survives a reboot, but a changed YAML value
    // wins, and YAML "none" can't be overridden from flash.
    if (this->runtime_limit_number_ != nullptr && this->yaml_runtime_limit_s_ != 0 &&
        stored.yaml_runtime_limit_s == this->yaml_runtime_limit_s_ &&
        stored.runtime_limit_s >= 1800)
      this->runtime_limit_s_ = stored.runtime_limit_s;
    this->boot_off_pending_ = stored.burner_on != 0;
    this->burner_maybe_on_ = this->boot_off_pending_;
  }
  this->current_state_.power = false;
  this->current_state_.light_level = 0;  // light can't be on with power off
  this->saved_ = stored;  // keeps burner_on until the boot OFF is queued
  if (this->runtime_limit_s_ == 0)
    ESP_LOGW(TAG, "Runtime limit is OFF (runtime_limit: none in the config): "
                  "nothing will turn the fireplace off by itself");

  ESP_LOGI(TAG, "Boot: settings %s, runtime limit %s, %s",
           have ? "restored" : "defaults",
           this->runtime_limit_s_ == 0 ? "off" : "on",
           this->boot_off_pending_ ? "burner was on: will send OFF"
                                   : "burner was off: sending nothing");
  this->publish_initial_states_();
}

void ProFlame2Component::publish_initial_states_() {
  if (this->power_switch_) this->power_switch_->publish_state(false);
  if (this->flame_number_) this->flame_number_->publish_state(this->current_state_.flame_level);
  if (this->fan_number_) this->fan_number_->publish_state(this->current_state_.fan_level);
  if (this->secondary_flame_switch_) this->secondary_flame_switch_->publish_state(false);
  if (this->aux_switch_) this->aux_switch_->publish_state(this->current_state_.aux_power);
  if (this->pilot_switch_) this->pilot_switch_->publish_state(this->current_state_.pilot_cpi);
  if (this->runtime_limit_number_)
    this->runtime_limit_number_->publish_state(this->runtime_limit_s_ / 3600.0f);
  if (this->remaining_runtime_sensor_) this->remaining_runtime_sensor_->publish_state(0);
  if (this->runtime_limit_cutoffs_sensor_) this->runtime_limit_cutoffs_sensor_->publish_state(0);
}

// Monitoring signals: the radio problem flag, published when it changes.
void ProFlame2Component::publish_monitoring_() {
  if (this->radio_problem_sensor_ != nullptr && this->spi_ready_) {
    const bool problem = this->radio_problem();
    if (!this->radio_problem_sensor_->has_state() || this->radio_problem_sensor_->state != problem)
      this->radio_problem_sensor_->publish_state(problem);
  }
}

void ProFlame2Component::publish_off_reason_(const char *reason) {
  if (this->last_off_reason_sensor_ != nullptr)
    this->last_off_reason_sensor_->publish_state(reason);
}

void ProFlame2Component::note_user_command() {
  this->last_user_command_ms_ = millis();
  this->runtime_warned_ = false;
}

void ProFlame2Component::set_runtime_limit_from_user(float hours) {
  // Off is only possible from the config (runtime_limit: none), never from
  // the UI: the smallest UI value is 0.5 h.
  if (std::isnan(hours) || hours < 0.5f) hours = 0.5f;
  this->runtime_limit_s_ = static_cast<uint32_t>(hours * 3600.0f + 0.5f);
  if (this->runtime_limit_number_)
    this->runtime_limit_number_->publish_state(this->runtime_limit_s_ / 3600.0f);
  ESP_LOGI(TAG, "Runtime limit set to %.1f h", hours);
  this->note_user_command();
}

void ProFlame2Component::safety_off(const char *reason) {
  ESP_LOGW(TAG, "Safety OFF: %s", reason);
  this->safety_offs_++;  // the thermostat steps aside on any safety OFF
  // A safety OFF is always a plain manual OFF: with the thermostat-mode bit
  // set the receiver reads the flame as a heat request and keeps burning.
  this->current_state_.thermostat = false;
  if (this->current_state_.power) {
    this->set_power(false);  // queues a send
  } else {
    this->queue_send();  // send OFF anyway
  }
  this->extra_off_sends_ = 2;
  this->next_extra_off_ms_ = millis() + kExtraOffGapMs;
  this->publish_off_reason_(reason);
}

void ProFlame2Component::save_settings_() {
  if (this->current_state_.power) this->burner_maybe_on_ = true;
  PersistedSettings now_s{};
  now_s.version = kSettingsVersion;
  now_s.burner_on = (this->burner_maybe_on_ || this->boot_off_pending_) ? 1 : 0;
  now_s.flame = this->current_state_.flame_level;
  now_s.fan = this->current_state_.fan_level;
  now_s.light = this->current_state_.power ? this->current_state_.light_level
                                           : this->remembered_light_level_;
  now_s.secondary = this->current_state_.power ? this->current_state_.secondary_flame
                                               : this->remembered_secondary_flame_;
  now_s.aux = this->current_state_.aux_power;
  now_s.pilot_cpi = this->current_state_.pilot_cpi;
  now_s.runtime_limit_s = this->runtime_limit_s_;
  now_s.yaml_runtime_limit_s = this->yaml_runtime_limit_s_;

  if (memcmp(&now_s, &this->saved_, sizeof(now_s)) == 0) return;
  const bool burner_changed = now_s.burner_on != this->saved_.burner_on;
  if (this->pref_settings_.save(&now_s)) {
    this->saved_ = now_s;
    // The burner flag decides what happens after an unexpected restart, so
    // write it through to flash at once instead of waiting for the next
    // preferences flush.
    if (burner_changed) global_preferences->sync();
  }
}

void ProFlame2Component::safety_loop_() {
  const uint32_t now = millis();

  // Boot OFF: the controller restarted while it had the burner on (crash,
  // watchdog, OTA, unplugged USB). Make sure the fire is out.
  if (this->boot_off_pending_ && this->spi_ready_) {
    this->boot_off_pending_ = false;
    if (this->identity_configured_) {
      this->safety_off("restarted while burner on");
    } else {
      ESP_LOGE(TAG, "Restarted while burner on, but no remote identity: cannot send OFF");
      this->burner_maybe_on_ = false;
    }
  }

  // Extra OFF repeats, 300 ms apart, while still off.
  if (this->extra_off_sends_ > 0 && !this->current_state_.power &&
      !this->send_pending_ && this->tx_state_ == TX_IDLE &&
      static_cast<int32_t>(now - this->next_extra_off_ms_) >= 0) {
    this->queue_send();
    this->extra_off_sends_--;
    this->next_extra_off_ms_ = now + kExtraOffGapMs;
  }

  // Runtime limit.
  uint32_t remaining_ms = 0;
  if (this->current_state_.power && this->runtime_limit_s_ > 0) {
    const uint32_t limit_ms = this->runtime_limit_s_ * 1000UL;
    const uint32_t elapsed = now - this->last_user_command_ms_;
    if (elapsed >= limit_ms) {
      this->safety_off("runtime limit reached");
      this->runtime_limit_cutoffs_++;
      if (this->runtime_limit_cutoffs_sensor_ != nullptr)
        this->runtime_limit_cutoffs_sensor_->publish_state(this->runtime_limit_cutoffs_);
    } else {
      remaining_ms = limit_ms - elapsed;
      if (remaining_ms <= kWarnBeforeLimitMs && !this->runtime_warned_) {
        this->runtime_warned_ = true;
        ESP_LOGW(TAG, "Runtime limit in %u min: fireplace will turn off",
                 static_cast<unsigned>(remaining_ms / 60000UL));
      }
    }
  }

  if (this->remaining_runtime_sensor_ != nullptr &&
      now - this->last_remaining_publish_ms_ >= kRemainingPublishMs) {
    this->last_remaining_publish_ms_ = now;
    float minutes = 0;
    if (this->current_state_.power)
      minutes = this->runtime_limit_s_ == 0 ? NAN : remaining_ms / 60000.0f;
    this->remaining_runtime_sensor_->publish_state(minutes);
  }

  this->publish_monitoring_();

  if (now - this->last_save_check_ms_ >= kSaveCheckMs) {
    this->last_save_check_ms_ = now;
    this->save_settings_();
  }
}

// Entity bridges.
void ProFlame2RuntimeLimitNumber::control(float value) {
  this->parent_->set_runtime_limit_from_user(value);
}
void ProFlame2ExtendButton::press_action() { this->parent_->extend_runtime(); }
void ProFlame2EmergencyOffButton::press_action() { this->parent_->safety_off("emergency off"); }

}  // namespace proflame2
}  // namespace esphome
