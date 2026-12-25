"""One visible control block per connected head; never a head selector."""

from emtk import SliderFlags, im, style
from emtk.i18n import tr

from chisurf.plugins.core.acq.live.laser import laser_diode_threshold


def _request(model, slot, value):
    model.power_selected_slot = slot
    model.power_poll(force=True)
    return model.request_power_target(value)


def _confirm_or_apply(app, model, action):
    nags_suppressed = getattr(model, "power_change_nags_suppressed", None)
    suppressed = (
        nags_suppressed()
        if nags_suppressed
        else bool(getattr(model, "advanced", False) or getattr(model, "power_change_ignore", False))
    )
    if model.power_change_references() and not suppressed:
        dialogs = getattr(app, "_power_change_dialogs", None)
        if dialogs is None:
            from chisurf.plugins.core.acq.gui.power_controls import PowerChangeDialogs

            dialogs = app._power_change_dialogs = PowerChangeDialogs(model, width=650)

        def confirmed(yes):
            if yes:
                if getattr(dialogs, "ignore_checked", False):
                    model.power_change_ignore = True
                action()
                model.power_change_invalidations.append(
                    {
                        "kind": "timing_irf",
                        "reason": "laser drive or pulse mode changed",
                        "average_power_calibration": "preserved",
                    }
                )

        dialogs.confirm(
            "Change laser drive / pulse mode?",
            "Changing laser drive or pulse mode may change the pulse shape and invalidate existing timing/IRF calibrations. Recorded files and diode calibration curves are retained. Apply this change?",
            on_answer=confirmed,
        )
    else:
        action()
        if model.power_change_references():
            model.power_change_invalidations.append(
                {
                    "kind": "timing_irf",
                    "reason": "laser drive or pulse mode changed",
                    "average_power_calibration": "preserved",
                }
            )


def _set_drive(model, slot, value):
    model.laser.set_head(slot, intensity_pct=value)
    model.laser_program = model.laser.capture()
    model.laser_applied = True
    model.power_message = f"Uncalibrated drive: {value:.1f} %. This is not measured optical power."
    model.power_poll(force=True)


def _set_pulsed(model, slot, pulsed):
    model.laser_off()
    model.laser.set_head(slot, pulsed=pulsed)
    model.laser_program = model.laser.capture()
    model.laser_applied = True
    model.power_poll(force=True)


def draw_laser_cards(app, model, state, width):
    model.power_poll(force=not bool(model._power_heads))
    heads = list(model._power_heads)
    if not heads:
        im.text_disabled(tr("Connect a laser to see its heads."))
        return
    if not hasattr(app, "_head_targets"):
        app._head_targets = {}
    if not hasattr(app, "_head_edits"):
        app._head_edits = {}
    laser_state = getattr(model, "_power_laser_state", None) or model.laser.state()
    busy = bool(model.power_servo is not None and model.power_servo.active)
    if getattr(model, "overcount_alert", False) and not getattr(model, "advanced", False):
        im.push_style_color(im.Col.TEXT, style.TEXT_DANGER)
        im.text(
            tr(
                "⚠ COUNT RATE TOO HIGH (> 1 MHz/ch) — Excitation shutter closed to protect detectors."
            )
        )
        im.pop_style_color()
        if im.small_button(tr("Override protection") + "##laser_cards_override"):
            model.overcount_override = True
            model.overcount_alert = False
            model.set_shutter("Excitation", True)
        im.set_item_tooltip(tr("Click to override 1 MHz protection and reopen excitation shutter."))
        im.separator()
    for head in heads:
        slot = head.slot
        name = model._power_label(head)
        im.push_id(f"laser_card_{slot}")
        im.separator()
        if getattr(app, "_editing_laser_name_slot", None) == slot:
            im.set_next_item_width(min(150.0, max(80.0, width - 40.0)))
            cur_edit = getattr(app, "_editing_laser_name_val", name)
            changed, new_val = im.input_text(f"##rename_{slot}", cur_edit)
            im.set_item_tooltip(tr("Enter keeps the name; empty takes the laser's own name again."))
            if changed:
                app._editing_laser_name_val = new_val
            state.rects[f"laser_rename_{slot}"] = im.get_item_rect()
            if im.is_item_deactivated_after_edit() or im.is_key_pressed(im.Key.ENTER):
                if not hasattr(model, "laser_custom_names"):
                    model.laser_custom_names = {}
                clean_name = app._editing_laser_name_val.strip() or str(
                    head.name or f"Laser slot {slot}"
                )
                model.laser_custom_names[slot] = clean_name
                app._editing_laser_name_slot = None
            elif im.is_item_deactivated():
                app._editing_laser_name_slot = None
        else:
            im.text(name)
            state.rects[f"laser_name_{slot}"] = im.get_item_rect()
            if im.is_item_hovered() and im.is_mouse_double_clicked(0):
                app._editing_laser_name_slot = slot
                app._editing_laser_name_val = name
            im.set_item_tooltip(tr("Double-click to rename this laser."))
        try:
            points = model.power_book._record(name)
        except ValueError:
            points = None
        if slot not in app._head_targets:
            effective = model.power_effective or {}
            app._head_targets[slot] = (
                float(effective.get("uw", 0)) if effective.get("laser") == name else 0.0
            )
        # the power adjust says both: "95 % (310 µW)" -- drive and, calibrated, the power
        drive_pct = float(head.intensity_pct)
        th = laser_diode_threshold(head)
        near_threshold = 0.0 < drive_pct <= th + 2.0
        warn = " ⚠" if near_threshold else ""
        th_tip = (
            f" ⚠ Near or below the lasing threshold (~{th:.0f} %): output unstable, timing "
            f"jitter up."
            if near_threshold
            else f" Stable lasing above ~{th:.0f} %."
        )
        on = (
            not laser_state.emission_blocked
            and head.intensity_pct > 0
            and (
                laser_state.oscillator is None
                or head.output < 0
                or laser_state.oscillator.output_enabled[head.output]
            )
        )
        # switched off with its power kept (uncalibrated drive): greyed until On; at 0 % or calibrated
        # (dragging the µW slider is what switches it on) it stays editable
        grey = (
            not on
            and not busy
            and points is None
            and head.intensity_pct > 0
            and not laser_state.emission_blocked
        )
        if grey:
            im.begin_disabled()
        if points:
            if slot not in app._head_edits and slot in model.power_targets_uw:
                app._head_targets[slot] = model.power_targets_uw[slot]
            if busy:
                im.begin_disabled()
            im.set_next_item_width(max(60.0, width - 60.0))  # On sits beside it
            changed, value = im.slider_float(
                "##power",
                app._head_targets[slot],
                points[0][1],
                points[-1][1],
                fmt=f"{drive_pct:.0f} %% (%.3g µW){warn}",
                flags=SliderFlags.ALWAYS_CLAMP,
            )
            rect = im.get_current_context().get_item_rect()
            state.rects[f"laser_target_{slot}"] = rect
            if slot == model.power_selected_slot:
                state.rects["power_target_uw"] = rect
            if changed:
                app._head_targets[slot] = value
                app._head_edits[slot] = value
            if (
                slot in app._head_edits
                and not im.is_item_active()
                and not busy
                and not getattr(app, "_rendering_inert", False)
            ):
                value = app._head_edits.pop(slot)
                _request(model, slot, value)
            im.set_item_tooltip(
                tr(
                    "Drag and release, or Ctrl-click and press Enter. Automatically turns other heads off and tunes this head using fresh diode readings. Changing power may change pulse shape and invalidate timing calibrations."
                )
                + th_tip
            )
            if busy:
                im.end_disabled()
        else:
            if busy:
                im.begin_disabled()
            im.set_next_item_width(max(60.0, width - 60.0))  # On sits beside it
            changed, value = im.slider_float(
                "##power",
                head.intensity_pct,
                0.0,
                100.0,
                fmt=f"%.0f %% (— µW){warn}",
                flags=SliderFlags.ALWAYS_CLAMP,
            )
            state.rects[f"laser_drive_{slot}"] = im.get_item_rect()
            key = ("percent", slot)
            if changed:
                app._head_edits[key] = value
            if (
                key in app._head_edits
                and not im.is_item_active()
                and not busy
                and not getattr(app, "_rendering_inert", False)
            ):
                value = app._head_edits.pop(key)
                _confirm_or_apply(
                    app, model, lambda slot=slot, value=value: _set_drive(model, slot, value)
                )
            im.set_item_tooltip(
                tr(
                    "No valid µW calibration: raw drive percentage. Editing the drive does not enable emission. Calibrate this head to use measured µW."
                )
                + th_tip
            )
            if busy:
                im.end_disabled()
        if grey:
            im.end_disabled()
        im.same_line()  # the switch on the power's row
        if busy:
            im.begin_disabled()
        changed, enabled = im.checkbox(tr("On"), on)
        state.rects[f"laser_on_{slot}"] = im.get_item_rect()
        if changed:
            if enabled:
                target = app._head_targets.get(slot, 0.0)
                if points and target > 0:
                    _request(model, slot, target)
                elif points is None and head.intensity_pct > 0:
                    # no shutter controller (the TimeHarp PC): nothing to confirm open
                    if model.shutters is None or (
                        model.set_shutter("Excitation", True)
                        and model.shutters.get_parameter("reported_excitation") == 1
                    ):
                        model.laser.set_head(slot, enabled=True)
                        model.laser_program = model.laser.capture()
                        model.laser_emission_on()
                    else:
                        model.power_message = (
                            "Excitation shutter is not confirmed open; emission was not enabled."
                        )
                else:
                    model.power_message = (
                        "Enter a positive calibrated µW target for this head first."
                    )
            else:
                # off keeps the head's power: On brings it back as it was
                st = model.laser.state()
                alone = st.oscillator is not None and head.output >= 0
                if alone:
                    model.laser.set_head(slot, enabled=False)
                others = [
                    h
                    for h in st.heads
                    if h.slot != slot
                    and h.intensity_pct > 0
                    and h.output >= 0
                    and st.oscillator is not None
                    and st.oscillator.output_enabled[h.output]
                ]
                if not alone or not others:
                    model.laser_off(user=True)
                model.laser_program = model.laser.capture()
            model.power_poll(force=True)
        # the last power message (a refused On, a calibration note) is the switch's tooltip,
        # not a paragraph under the cards
        im.set_item_tooltip(
            tr(
                "Per-head optical switch. On uses this head’s entered calibrated target (uncalibrated: its drive); Off stops the head and keeps its power for the next On. Global Laser off remains available while recording."
            )
            + (f"\n\n{model.power_message}" if model.power_message else "")
        )
        simple = not model.ui.instrument_detail  # Simple (user_modes.json): the power and On only
        if busy and simple:
            im.end_disabled()
        if not simple:  # Advanced: the head's other switches on the next row
            changed, pulsed = im.checkbox(tr("Pulsed"), head.pulsed)
            state.rects[f"laser_pulsed_{slot}"] = im.get_item_rect()
            if changed:
                _confirm_or_apply(
                    app, model, lambda slot=slot, pulsed=pulsed: _set_pulsed(model, slot, pulsed)
                )
            im.set_item_tooltip(
                tr(
                    "Checked: pulsed. Unchecked: CW. Switching blocks emission; previous timing calibrations cannot be reused at a different pulse mode."
                )
            )
            im.same_line()
            if im.small_button(tr("Calibrate")):
                model.power_selected_slot = slot
                app.power_panel.model.laser_name = name
                app.focus_dock("power_calibration")
            state.rects[f"laser_calibrate_{slot}"] = im.get_item_rect()
            im.set_item_tooltip(
                tr("Open the manual average-power calibration panel for this laser.")
            )
            im.same_line()
            if im.small_button(tr("Full pwr")):
                max_target = points[-1][1] if points else 1000.0
                if points:
                    app._head_targets[slot] = max_target
                    _confirm_or_apply(
                        app,
                        model,
                        lambda slot=slot, max_target=max_target: _request(model, slot, max_target),
                    )
                else:
                    _confirm_or_apply(app, model, lambda slot=slot: _set_drive(model, slot, 100.0))
            state.rects[f"laser_full_{slot}"] = im.get_item_rect()
            im.set_item_tooltip(
                tr(
                    "Set laser to maximum power (1000 µW / 1 mW when calibrated, or 100% drive). Changing power may change pulse shape and invalidate timing calibrations."
                )
            )
            if busy:
                im.end_disabled()
        state.rects[f"laser_drive_pct_{slot}"] = state.rects.get(
            f"laser_target_{slot}"
        ) or state.rects.get(f"laser_drive_{slot}")
        if slot == model.power_selected_slot:
            state.rects[f"laser_info_{slot}"] = state.rects[f"laser_drive_pct_{slot}"]
        im.pop_id()
