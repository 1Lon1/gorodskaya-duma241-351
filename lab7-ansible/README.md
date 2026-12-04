# Lab 7 — Configuration Management with Ansible

## 1. Overview

This project automates Linux server configuration using Ansible.

Ansible Control Node:
- app-server: 192.168.56.10

Managed Nodes:
- app-server: 192.168.56.10
- db-server: 192.168.56.20

Operating system: Debian GNU/Linux 13.

Ansible is executed from app-server. The app-server is managed locally, while db-server is accessed over SSH.

## 2. Project structure

- ansible.cfg — Ansible configuration
- inventory/ — hosts and variables
- inventory/group_vars/ — shared and group-specific variables
- inventory/host_vars/ — host-specific variables
- environments/dev/ — development settings
- environments/prod/ — production settings
- roles/common/ — base packages
- roles/users/ — managed users and SSH keys
- roles/database/ — PostgreSQL service
- roles/app/ — application environment configuration
- playbooks/ — automation entry points
- secrets/ — encrypted Ansible Vault data

## 3. Requirements

- Debian 13 managed hosts
- Python 3
- SSH access
- Ansible Core 2.19.11 on the control node
- ansible.posix collection

## 4. Running playbooks

Run commands from the lab7-ansible directory.

Configure base packages:

    ansible-playbook playbooks/base.yml -K

Configure managed users:

    ansible-playbook playbooks/users.yml -K

Configure PostgreSQL:

    ansible-playbook playbooks/database.yml -K

Configure DEV application settings:

    ansible-playbook playbooks/app.yml \
      -e environment_vars=environments/dev/vars.yml -K

Configure PROD application settings:

    ansible-playbook playbooks/app.yml \
      -e environment_vars=environments/prod/vars.yml -K

## 5. Idempotency

Playbooks use Ansible modules such as apt, user, file, template and systemd.

Repeated execution should not produce changes when the target state is already correct.

Idempotency was verified by running the base, users, database and application playbooks more than once.

## 6. Configuration drift

The application configuration is generated from a Jinja2 template:

    roles/app/templates/app.env.j2

The generated file is:

    /etc/gorodskaya-duma/app.env

Configuration drift was demonstrated using an isolated temporary file (/tmp/ansible-drift-demo.env) and the same Jinja2 template. Ansible detected the incorrect APP_LOG_LEVEL=WARNING value and restored APP_LOG_LEVEL=INFO. The first run reported changed=1; the second run reported changed=0. The live application configuration was not modified.

## 7. Secrets management

Sensitive demonstration data is stored in:

    secrets/vault.yml

The file is encrypted using Ansible Vault.

The Vault password file is:

    secrets/.vault_pass

It is excluded from Git using .gitignore and must never be committed.

To inspect the encrypted file:

    ansible-vault view secrets/vault.yml --vault-password-file secrets/.vault_pass

## 8. CI validation

GitHub Actions workflow:

    .github/workflows/ansible-ci.yml

It validates:
- Ansible installation
- Vault encryption header and password-file exclusion
- Inventory structure
- Playbook syntax
- DEV and PROD configurations

CI performs validation only. It does not modify managed servers.

## 9. Security

- SSH key authentication is used.
- Managed users are configured through Ansible.
- Vault password files are excluded from Git.
- Encrypted Vault data can be committed.
- CODEOWNERS assigns ownership of critical Ansible files; required review is enforced through repository branch protection.
- CI uses read-only repository permissions.

## 10. Scope and limitations

The application role currently generates an environment configuration file.
It does not replace or restart the existing application containers.

The database role manages the existing PostgreSQL service without recreating the database or modifying its data.

Docker and firewall configuration are not modified by these playbooks.
