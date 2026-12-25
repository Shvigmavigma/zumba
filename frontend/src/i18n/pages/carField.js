// Copy for the car of an entry (src/components/CarField.vue) and the classes in the race editor.
export default {
  ru: {
    carField: {
      chooseClass: 'Выберите класс',
      chooseCar: 'Выберите машину',
      classFirst: 'Сначала выберите класс',
      classHint: 'В этой гонке несколько классов, у каждого свой зачёт.',
      carHint: 'Только машины выбранного класса.',
      notChosen: 'Машина не выбрана',
      lead: 'Выберите класс, машину и номер. После отправки вы появитесь в списке участников, а отменить заявку можно здесь же.',
      noClass: 'Без класса',
      staleResults: 'У гонки уже есть результаты. Правка классов их не пересчитает: после сохранения загрузите файл или протокол заново.',
      errors: {
        multiclass_ac_only: 'Несколько классов можно задать только гонке Assetto Corsa.',
        multiclass_championship_not_supported: 'У этапа чемпионата может быть только один класс.',
        multiclass_too_few_classes: 'Выберите хотя бы два класса.',
        multiclass_duplicate_class: 'Класс {class_name} выбран дважды.',
        multiclass_car_in_two_classes: 'Машина {car} попала сразу в два класса: {classes}. Снимите её здесь или оставьте в одном классе в списках машин игры.'
      },
      editorClasses: 'Классы и машины',
      editorClassesHint: 'Отметьте несколько, чтобы сделать гонку мультиклассовой: пилот сначала выберет класс, потом машину.'
    }
  },
  en: {
    carField: {
      chooseClass: 'Choose a class',
      chooseCar: 'Choose a car',
      classFirst: 'Choose a class first',
      classHint: 'This race has several classes, each with its own standings.',
      carHint: 'Only the cars of the chosen class.',
      notChosen: 'No car chosen',
      lead: 'Pick a class, a car and a number. Once sent you appear in the entry list, and you can withdraw right here.',
      noClass: 'No class',
      staleResults: 'This race already has results. Changing the classes does not recount them: upload the file or enter the results again after saving.',
      errors: {
        multiclass_ac_only: 'Only an Assetto Corsa race can have several classes.',
        multiclass_championship_not_supported: 'A championship stage can have one class only.',
        multiclass_too_few_classes: 'Choose at least two classes.',
        multiclass_duplicate_class: 'The class {class_name} is chosen twice.',
        multiclass_car_in_two_classes: 'The car {car} is in two classes: {classes}. Untick it here, or keep it in one class in the car lists of the game.'
      },
      editorClasses: 'Classes and cars',
      editorClassesHint: 'Tick several to make a multiclass race: the pilot picks a class first, then a car.'
    }
  }
}
