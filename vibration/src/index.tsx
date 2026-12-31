import { callable, definePlugin, toaster } from "@decky/api";
import { ButtonItem, Field, PanelSection, PanelSectionRow, SliderField, ToggleField, staticClasses } from "@decky/ui";
import { useEffect, useState } from "react";
import { FaWaveSquare } from "react-icons/fa";

const TITLE = "Vibration";

type Strength = [left: number, right: number];

const getStrength = callable<[], Strength | null>("get_strength");
const setStrength = callable<[left: number, right: number], void>("set_strength");
const hasTriggerMotors = callable<[], boolean>("has_trigger_motors");
const test = callable<[], void>("test");
const testTriggers = callable<[], void>("test_triggers");

const failed = (body: string) => (error: unknown) => {
  console.error(`${TITLE}:`, error);
  toaster.toast({ title: TITLE, body });
};

function Content() {
  const [strength, setShown] = useState<Strength | null>();
  const [linked, setLinked] = useState(true);
  const [triggers, setTriggers] = useState(false);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    getStrength().then(
      (current) => {
        setShown(current);
        // Different strengths can only come from separate sliders.
        setLinked(!current || current[0] === current[1]);
      },
      () => setShown(null),
    );
    void hasTriggerMotors().then(setTriggers);
  }, []);

  if (strength === undefined) return null;
  if (strength === null) {
    return (
      <PanelSection>
        <PanelSectionRow>
          <Field description="No ROG Ally controller found." />
        </PanelSectionRow>
      </PanelSection>
    );
  }

  const change = (left: number, right: number) => {
    setShown([left, right]);
    setStrength(left, right).catch(failed("Couldn't change the strength."));
  };
  const [left, right] = strength;
  const slider = (label: string, value: number, onChange: (value: number) => void) => (
    <PanelSectionRow>
      <SliderField
        label={label}
        value={value}
        min={0}
        max={100}
        step={5}
        showValue
        valueSuffix="%"
        onChange={onChange}
      />
    </PanelSectionRow>
  );
  const testButton = (label: string, action: () => Promise<void>) => (
    <PanelSectionRow>
      <ButtonItem
        layout="below"
        bottomSeparator="none"
        disabled={testing}
        onClick={() => {
          setTesting(true);
          void action()
            .catch(failed("The test didn't work."))
            .finally(() => setTesting(false));
        }}
      >
        {label}
      </ButtonItem>
    </PanelSectionRow>
  );

  return (
    <PanelSection>
      <PanelSectionRow>
        <ToggleField
          label="Same strength on both sides"
          checked={linked}
          onChange={(value) => {
            setLinked(value);
            if (value && left !== right) change(left, left);
          }}
        />
      </PanelSectionRow>
      {linked ? (
        slider("Strength", left, (value) => change(value, value))
      ) : (
        <>
          {slider("Left", left, (value) => change(value, right))}
          {slider("Right", right, (value) => change(left, value))}
        </>
      )}
      {testButton(triggers ? "Test grips" : "Test", test)}
      {triggers && testButton("Test triggers", testTriggers)}
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: TITLE,
  titleView: <div className={staticClasses.Title}>{TITLE}</div>,
  content: <Content />,
  icon: <FaWaveSquare />,
}));
