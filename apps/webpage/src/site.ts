import type { Site } from 'plasma-webpage/src/docs/sites';

const apex: Site = {
  name: 'Apex',
  url: 'https://apex.danitrrga.com',
  // The docs of Apex are offline while its landing page is made. Delete this line and publish to bring them back.
  offlineTo: 'https://github.com/danitrrga/apex',
  repo: 'https://github.com/danitrrga/apex',
  marks: '/apex',
  other: { title: 'Plasma', href: 'https://plasma.danitrrga.com/' },
  menu: [
    { title: 'Get started', pages: ['what-apex-is', 'install', 'your-first-piece-of-work'] },
    { title: 'How it works', pages: ['from-idea-to-merge', 'planning-with-you', 'how-agents-build-it', 'how-reviews-work', 'what-the-gate-lets-through'] },
    { title: 'Do it', pages: ['watch-it-in-orca', 'say-what-your-project-is-for', 'fix-something-small', 'pick-up-stopped-work', 'use-it-in-a-team', 'use-it-without-plasma'] },
    { title: 'Look it up', pages: ['skills', 'commands', 'settings'] },
    { title: 'Help', pages: ['when-something-breaks'] },
  ],
};

export default apex;
