# UIAutomator2 integration

The project uses the published `uiautomator2` package as its Android UI backend and `adbutils` for explicit device discovery.

## Implemented device operations

- wake the display;
- launch, stop, and wait for an Android application;
- press Android keys;
- tap screen coordinates;
- swipe with an explicit duration;
- wait for an element;
- read element metadata;
- tap an element;
- clear and set element text;
- read the compressed Android UI hierarchy.

`UiQuery` supports exact text, partial text, class name, resource ID, accessibility description, partial description, and selector instance.

## Semantic locator layer

Page specifications do not call UIAutomator2 directly. A `LocatorResolver` converts stable semantic locators into `UiQuery` objects. Text, class, and resource-ID locators work directly. Structural locators require an explicit device/Xiaohongshu-version calibration entry.

The resolver never guesses screen coordinates for an unknown control.

## Preparation executor

`PreparationExecutor` can execute the reversible part of a comment plan. Before the first device action it verifies:

- explicit live-execution confirmation;
- the comment fingerprint;
- the absence of irreversible and publish actions;
- every required structural locator.

The executor always stops at `stop_for_confirmation`; it has no automatic publish operation.

The account reader, note navigator, and note identity reader are injected services. This keeps account mapping and note navigation separate from the generic UI backend and makes them independently testable.
