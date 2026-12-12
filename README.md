# Mote

Tells whether a photo was shot on film. Returns a score from 0 (digital) to 1 (film).

**Status:** early work, nothing usable yet.

The score is a signal for a human reviewer, not proof. Film emulation with real grain overlays can fool it.

## Roadmap

- [ ] Project setup
- [ ] Dataset and a fixed test set, split by source (scanner, camera, app)
- [ ] Baseline: pretrained backbone with a simple classifier on top
- [ ] Full-resolution crops, so grain is not lost by resizing
- [ ] A second, harder test set of film emulation (presets, simulations, added grain)
- [ ] Command-line tool: `mote check photo.jpg`
- [ ] HTTP service
- [ ] Release: licence, model card, published weights
