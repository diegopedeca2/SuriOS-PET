#include "pet/pet_core.hpp"

#include <algorithm>

namespace pet {

AnimationPlayer::AnimationPlayer(AnimationCatalog& catalog, uint16_t tick_ms)
    : catalog_(catalog), tick_ms_(tick_ms == 0 ? 1 : tick_ms) {}

bool AnimationPlayer::set(const char* animation, uint8_t direction, bool loop) {
    if (animation == nullptr || catalog_.frameCount(animation, direction) == 0) {
        return false;
    }
    animation_ = animation;
    direction_ = direction;
    frame_index_ = 0;
    elapsed_ms_ = 0;
    loop_ = loop;
    finished_ = false;
    return true;
}

uint16_t AnimationPlayer::frameDurationMs() const {
    FrameView view;
    if (!catalog_.frame(animation_, direction_, frame_index_, view)) {
        return tick_ms_;
    }
    const uint32_t duration = static_cast<uint32_t>(view.duration_ticks) * tick_ms_;
    return static_cast<uint16_t>(std::min<uint32_t>(duration, 65535));
}

void AnimationPlayer::update(uint32_t elapsed_ms) {
    if (finished_) {
        return;
    }
    elapsed_ms_ += elapsed_ms;
    while (elapsed_ms_ >= frameDurationMs()) {
        elapsed_ms_ -= frameDurationMs();
        const uint16_t count = catalog_.frameCount(animation_, direction_);
        if (frame_index_ + 1 < count) {
            ++frame_index_;
        } else if (loop_) {
            frame_index_ = 0;
        } else {
            finished_ = true;
            break;
        }
    }
}

bool AnimationPlayer::draw(Display& display) const {
    FrameView view;
    if (!catalog_.frame(animation_, direction_, frame_index_, view)) {
        return false;
    }
    display.drawFrame(view);
    return true;
}

PetController::PetController(AnimationCatalog& catalog, Display& display, Storage* storage, uint16_t tick_ms)
    : catalog_(catalog), display_(display), storage_(storage), player_(catalog, tick_ms) {}

void PetController::begin() {
    display_.begin();
    if (storage_ != nullptr) {
        storage_->load(stats_);
    }
    setState(PetState::Idle);
    render();
}

void PetController::update(uint32_t elapsed_ms) {
    player_.update(elapsed_ms);
    updateStats(elapsed_ms);
    if (player_.finished() && isOneShot(state_)) {
        setState(PetState::Idle);
    }
    render();
}

void PetController::handle(PetEvent event) {
    switch (event) {
        case PetEvent::Wake: setState(PetState::Idle); break;
        case PetEvent::Walk: setState(PetState::Walk); break;
        case PetEvent::Sleep: setState(PetState::Sleep); break;
        case PetEvent::Hurt: setState(PetState::Hurt); break;
        case PetEvent::Attack: setState(PetState::Attack); break;
        case PetEvent::Charge: setState(PetState::Charge); break;
        case PetEvent::Emit: setState(PetState::Emit); break;
        case PetEvent::Hop: setState(PetState::Hop); break;
        case PetEvent::Rotate: setState(PetState::Rotate); break;
        case PetEvent::Shoot: setState(PetState::Shoot); break;
        case PetEvent::Swing: setState(PetState::Swing); break;
        case PetEvent::Double: setState(PetState::Double); break;
    }
}

void PetController::setDirection(uint8_t direction) {
    direction_ = direction;
    setState(state_);
}

const char* PetController::animationName(PetState state) {
    switch (state) {
        case PetState::Idle: return "Idle";
        case PetState::Walk: return "Walk";
        case PetState::Sleep: return "Sleep";
        case PetState::Hurt: return "Hurt";
        case PetState::Attack: return "Attack";
        case PetState::Charge: return "Charge";
        case PetState::Emit: return "Emit";
        case PetState::Hop: return "Hop";
        case PetState::Rotate: return "Rotate";
        case PetState::Shoot: return "Shoot";
        case PetState::Swing: return "Swing";
        case PetState::Double: return "Double";
    }
    return "Idle";
}

bool PetController::isOneShot(PetState state) {
    switch (state) {
        case PetState::Hurt:
        case PetState::Attack:
        case PetState::Charge:
        case PetState::Emit:
        case PetState::Hop:
        case PetState::Rotate:
        case PetState::Shoot:
        case PetState::Swing:
        case PetState::Double:
            return true;
        case PetState::Idle:
        case PetState::Walk:
        case PetState::Sleep:
            return false;
    }
    return false;
}

void PetController::setState(PetState state) {
    state_ = state;
    player_.set(animationName(state_), direction_, !isOneShot(state_));
}

void PetController::updateStats(uint32_t elapsed_ms) {
    stats_elapsed_ms_ += elapsed_ms;
    while (stats_elapsed_ms_ >= 1000) {
        stats_elapsed_ms_ -= 1000;
        if (stats_.hunger < 100) ++stats_.hunger;
        if (stats_.energy > 0 && state_ != PetState::Sleep) --stats_.energy;
        if (state_ == PetState::Sleep && stats_.energy < 100) ++stats_.energy;
        if (storage_ != nullptr) {
            storage_->save(stats_);
        }
    }
}

void PetController::render() {
    display_.clear(0x0000);
    player_.draw(display_);
}

}  // namespace pet
