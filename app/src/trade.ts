// One trade row, made from what a person typed (#176). No screen is here: the
// form shows the fields, asks this file whether the row may be saved, and hands
// the row to the save step (#177). Nothing is written to the sheet from here.

const GROUPED = (mark: string) =>
  new RegExp(`^[1-9]\\d{0,2}(?:\\${mark}\\d{3})+$`);

// A double holds 15 significant digits, and `plainForm` shows 20 decimals: a
// text with more would be saved rounded, or shown as 0, with no word of it.
const MAX_DIGITS = 15;
const MAX_DECIMALS = 20;

// The number a typed text means, or nothing when it is not one. Both marks
// present: the last is the decimal mark. A mark repeated is a thousands mark.
// A lone `,` with exactly three digits after it and a non-zero head is a
// thousands mark (`1,500`), else a decimal mark (`2,5`). A lone `.` is always
// the decimal mark (`2.345` is not 2345). A minus sign is read only when the
// caller allows it (a reverse split's quantity).
export function readNumber(text: string, negative = false): number | undefined {
  let rest = text.trim();
  let sign = 1;
  if (rest.startsWith("-")) {
    if (!negative) return undefined;
    sign = -1;
    rest = rest.slice(1);
  }
  if (!/^[\d.,]+$/.test(rest) || !/\d/.test(rest)) return undefined;
  // The number of a plain digit string, or nothing when it would not be held
  // as typed. Never -0.
  const whole = (value: string) => {
    const [int = "", decimals = ""] = value.split(".");
    const digits = (int + decimals).replace(/^0+/, "");
    if (digits.length > MAX_DIGITS || decimals.length > MAX_DECIMALS) {
      return undefined;
    }
    const number = Number(value);
    return number === 0 ? 0 : sign * number;
  };
  const marks = (mark: string) => rest.split(mark).length - 1;
  const comma = rest.lastIndexOf(",");
  const dot = rest.lastIndexOf(".");

  if (comma < 0 && dot < 0) return whole(rest);
  if (comma >= 0 && dot >= 0) {
    const [decimal, group] = comma > dot ? [",", "."] : [".", ","];
    const at = rest.lastIndexOf(decimal);
    const head = rest.slice(0, at);
    const tail = rest.slice(at + 1);
    if (marks(decimal) !== 1 || !/^\d+$/.test(tail)) return undefined;
    if (!GROUPED(group).test(head)) return undefined;
    return whole(`${head.split(group).join("")}.${tail}`);
  }
  const mark = comma >= 0 ? "," : ".";
  if (marks(mark) > 1) {
    return GROUPED(mark).test(rest)
      ? whole(rest.split(mark).join(""))
      : undefined;
  }
  const [head = "", tail = ""] = rest.split(mark);
  if (mark === "," && /^[1-9]\d{0,2}$/.test(head) && /^\d{3}$/.test(tail)) {
    return whole(head + tail);
  }
  if (!/^\d*$/.test(head) || !/^\d+$/.test(tail)) return undefined;
  return whole(`${head || "0"}.${tail}`);
}

// A number written with no thousands mark and `.` as its decimal mark: 1500,
// 2.5, 1300000.5. Never in exponent form.
export function plainForm(value: number): string {
  return value.toLocaleString("en-US", {
    useGrouping: false,
    maximumFractionDigits: 20,
  });
}

// What to show under a number field when it is left (decided 2026-12-10): the
// plain form of the number read, only when it differs from the typed text, so
// `1,500` and `1.500` show theirs and `1500` and `2.5` show nothing. It never
// uses the screen language's grouping, which would look the same to a person
// who meant 1.5 by `1,500`.
export function readAs(text: string, negative = false): string | undefined {
  const value = readNumber(text, negative);
  if (value === undefined) return undefined;
  const plain = plainForm(value);
  return plain === text.trim() ? undefined : plain;
}
