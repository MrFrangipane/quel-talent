import { definePreset } from '@primeuix/themes';
import Aura from '@primeuix/themes/aura';

/**
 * Aura with the app's pink as primary colour. The main shade is darker than `pink.500`, so that it can be read
 * (WCAG AA) as white text on it, and as text on white, on the page and on its own lightest shade.
 */
export const QuelTalentPreset = definePreset(Aura, {
  semantic: {
    primary: {
      50: '{pink.50}',
      100: '{pink.100}',
      200: '{pink.200}',
      300: '{pink.300}',
      400: '{pink.400}',
      500: '#d12270',
      600: '{pink.700}',
      700: '{pink.800}',
      800: '{pink.900}',
      900: '{pink.950}',
      950: '{pink.950}',
    },
  },
});
