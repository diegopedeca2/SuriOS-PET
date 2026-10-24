#pragma once

#include <cstdint>

namespace pet {

struct FrameView {
    const uint8_t* rgb565 = nullptr;
    const uint8_t* mask = nullptr;
    uint16_t width = 0;
    uint16_t height = 0;
    int16_t x = 0;
    int16_t y = 0;
    uint16_t duration_ticks = 1;
};

class Display {
public:
    virtual ~Display() = default;
    virtual void begin() = 0;
    virtual void clear(uint16_t rgb565) = 0;
    virtual void drawFrame(const FrameView& frame) = 0;
};

class AnimationCatalog {
public:
    virtual ~AnimationCatalog() = default;
    virtual uint16_t frameCount(const char* animation, uint8_t direction) const = 0;
    virtual bool frame(const char* animation, uint8_t direction, uint16_t index, FrameView& output) const = 0;
};

struct PetStats {
    uint8_t hunger = 80;
    uint8_t energy = 80;
    uint8_t happiness = 80;
};

class Storage {
public:
    virtual ~Storage() = default;
    virtual bool load(PetStats& output) = 0;
    virtual bool save(const PetStats& value) = 0;
};

enum class PetState : uint8_t {
    Idle,
    Walk,
    Sleep,
    Hurt,
    Attack,
    Charge,
    Emit,
    Hop,
    Rotate,
    Shoot,
    Swing,
    Double,
};

enum class PetEvent : uint8_t {
    Wake,
    Walk,
    Sleep,
    Hurt,
    Attack,
    Charge,
    Emit,
    Hop,
    Rotate,
    Shoot,
    Swing,
    Double,
};

class AnimationPlayer {
public:
    AnimationPlayer(AnimationCatalog& catalog, uint16_t tick_ms = 16);

    bool set(const char* animation, uint8_t direction, bool loop);
    void update(uint32_t elapsed_ms);
    bool draw(Display& display) const;
    bool finished() const { return finished_; }
    const char* animation() const { return animation_; }
    uint8_t direction() const { return direction_; }
    uint16_t index() const { return frame_index_; }

private:
    uint16_t frameDurationMs() const;

    AnimationCatalog& catalog_;
    const char* animation_ = "Idle";
    uint8_t direction_ = 0;
    uint16_t frame_index_ = 0;
    uint16_t tick_ms_ = 16;
    uint32_t elapsed_ms_ = 0;
    bool loop_ = true;
    bool finished_ = false;
};

class PetController {
public:
    PetController(AnimationCatalog& catalog, Display& display, Storage* storage = nullptr, uint16_t tick_ms = 16);

    void begin();
    void update(uint32_t elapsed_ms);
    void handle(PetEvent event);
    void setDirection(uint8_t direction);

    PetState state() const { return state_; }
    const PetStats& stats() const { return stats_; }
    const AnimationPlayer& player() const { return player_; }

private:
    static const char* animationName(PetState state);
    static bool isOneShot(PetState state);
    void setState(PetState state);
    void updateStats(uint32_t elapsed_ms);
    void render();

    AnimationCatalog& catalog_;
    Display& display_;
    Storage* storage_ = nullptr;
    AnimationPlayer player_;
    PetState state_ = PetState::Idle;
    PetStats stats_{};
    uint8_t direction_ = 0;
    uint32_t stats_elapsed_ms_ = 0;
};

}  // namespace pet
