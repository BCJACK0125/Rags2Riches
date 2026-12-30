import { config } from "@remotion/eslint-config-flat";

// full-width spaces are normal in Chinese copy
export default [...config, { rules: { "no-irregular-whitespace": "off" } }];
