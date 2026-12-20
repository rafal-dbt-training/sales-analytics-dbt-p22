{% macro pct_of_target(actual, target) %}
round(100.0 * coalesce({{ actual }}, 0) / nullif({{ target }}, 0), 2)
{% endmacro %}
