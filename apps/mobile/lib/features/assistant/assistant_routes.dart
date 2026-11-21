import 'dart:convert';

import '../../api/models.dart';

/// Where an "open" action leads. [push] keeps the chat underneath so Back returns to it; tab screens are gone to
/// instead, because they live inside the bottom-navigation shell.
class AssistantTarget {
  const AssistantTarget(this.location, {required this.push});

  final String location;
  final bool push;
}

/// Routes the server can send whose screens are not built yet. Their buttons are hidden and the reply text stays.
/// Remove a route from here once its screen exists and add it to [_screens] or [targetFor].
const assistantRoutesNotBuiltYet = <String>{};

const _screens = <String, AssistantTarget>{
  'scam_sos': AssistantTarget('/scam-sos', push: true),
  'hospitals': AssistantTarget('/hospitals', push: true),
  'money_owed': AssistantTarget('/recover', push: false),
  'appeal_new': AssistantTarget('/recover/appeals/new', push: false),
  'consents': AssistantTarget('/more/consents', push: false),
  'alerts': AssistantTarget('/alerts', push: false),
  'readiness': AssistantTarget('/home', push: false),
  'help': AssistantTarget('/more', push: false),
  'subscriptions': AssistantTarget('/subscriptions', push: true),
};

/// The params each route passes on to its screen as query parameters; anything else the server sends is dropped.
const _forwarded = <String, List<String>>{
  'afford': ['item', 'price', 'category', 'down_payment'],
  'loans': ['category', 'amount', 'tenure_months'],
  'consents': ['template'],
};

/// Money-picture routes and the Insights tab each opens.
const _insightsTabs = {'insights': 'spending', 'net_worth': 'net-worth', 'credit': 'credit', 'what_if': 'what-if'};

const _paths = {'afford': '/afford', 'loans': '/loans', 'consents': '/more/consents'};

/// The screen for [action], or null when there is none to show (a reply, or a route not built yet).
AssistantTarget? targetFor(ChatAction action) {
  if (!action.isOpen || assistantRoutesNotBuiltYet.contains(action.route)) return null;
  if (action.route == 'sos') {
    final text = action.params['text'];
    return AssistantTarget(
      Uri(path: '/sos', queryParameters: text is String && text.isNotEmpty ? {'text': text} : null).toString(),
      push: true,
    );
  }
  if (action.route == 'plan') {
    final scenarios = action.params['scenarios'];
    final allocate = action.params['allocate_to'];
    final query = {
      if (scenarios is List && scenarios.isNotEmpty) 'scenarios': jsonEncode(scenarios),
      if (allocate is String && allocate.isNotEmpty) 'allocate_to': allocate,
    };
    return AssistantTarget(Uri(path: '/plan', queryParameters: query.isEmpty ? null : query).toString(), push: true);
  }
  if (action.route == 'reviews') {
    final month = action.params['month'];
    return AssistantTarget(
      month is String && RegExp(r'^\d{4}-\d{2}$').hasMatch(month) ? '/reviews/$month' : '/reviews',
      push: true,
    );
  }
  if (action.route == 'goals') {
    final draft = GoalDraft.fromJson(action.params).toQuery();
    return AssistantTarget(
      Uri(path: '/goals', queryParameters: draft.isEmpty ? null : {'add': '1', ...draft}).toString(),
      push: false,
    );
  }
  if (_insightsTabs[action.route] case final tab?) {
    final delay = action.params['salary_delay_days'];
    return AssistantTarget(
      Uri(
        path: '/insights',
        queryParameters: {'tab': tab, if (tab == 'what-if' && delay != null) 'salary_delay_days': '$delay'},
      ).toString(),
      push: true,
    );
  }
  if (_forwarded[action.route] case final keys?) {
    final query = {
      for (final key in keys)
        if (action.params[key] case final value? when '$value'.isNotEmpty) key: '$value',
    };
    return AssistantTarget(
      Uri(path: _paths[action.route], queryParameters: query.isEmpty ? null : query).toString(),
      push: action.route != 'consents',
    );
  }
  return _screens[action.route];
}
