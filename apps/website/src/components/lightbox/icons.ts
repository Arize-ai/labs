const PATHS = {
  expand: '<path d="M10 6l3.5-3.5M10 2.5h3.5V6M6 10l-3.5 3.5M6 13.5H2.5V10" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
  close: '<path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
  prev: '<path d="M10 3.5L5.5 8l4.5 4.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
  next: '<path d="M6 3.5L10.5 8 6 12.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
};

export const icon = (name: keyof typeof PATHS) => `<svg viewBox="0 0 16 16" aria-hidden="true">${PATHS[name]}</svg>`;
