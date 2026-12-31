DevSecOps Honeypot Factory

A pipeline demonstration that builds, deploys and analyses an SSH honeypot. It is a learning project.

## The problem
To defend SSH access, it helps to see how login attempts behave. Setting up a decoy by hand is slow and hard to repeat consistently.

## What it does
- Builds a Cowrie SSH honeypot with GitHub Actions
- Deploys it with Ansible
- Analyses the JSON logs it produces

## Why a honeypot
A honeypot is a decoy that looks like a real system and records what visitors try to do. It should be kept separate from anything that holds real data.

## Why automate it
When the build and deployment are written as code, the same setup can be recreated, reviewed and changed in one place.

## Built with
Cowrie, Ansible, Docker and GitHub Actions.

## Limits
The log analysis has been exercised on synthetic demo data. The results do not describe real attackers or real-world attack trends.
