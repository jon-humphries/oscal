*** Settings ***
Documentation   Verify system configuration (hostname, domain name)
Suite Setup     Run Only Once   Get Configs
Resource        ../iosxe_common.resource
Default Tags    config   iosxe   system

*** Test Cases ***

{% for device in iosxe.devices | default([]) %}
{% if device.configuration.system is defined %}
Get Config {{ device.name }}
    ${config}=   Get Parallel Value For Key   {{ device.name }}_config
    Set Suite Variable   ${config}

{% if device.configuration.system.hostname is defined %}
Verify Hostname Device {{ device.name }}
    Should Be Equal Value Xml String   ${config}   data/native/hostname   {{ device.configuration.system.hostname }}
{% endif %}
{% if device.configuration.system.ip_domain_name is defined %}
Verify Domain Name Device {{ device.name }}
    Should Be Equal Value Xml String   ${config}   data/native/ip/domain/name   {{ device.configuration.system.ip_domain_name }}
{% endif %}
{% endif %}
{% endfor %}
